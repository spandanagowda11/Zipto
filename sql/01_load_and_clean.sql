-- =============================================================================
-- Zippto Night Owl v1.1 — 01_load_and_clean.sql (SQLite SQL)
-- Raw tables (raw_orders, raw_customers, raw_stores, raw_riders,
-- raw_experiment, raw_cost_rider, raw_cost_sheet) are loaded untouched from
-- data/raw/ by src/build_pipeline.py. This script performs 100% of cleaning.
-- =============================================================================

DROP TABLE IF EXISTS stg_orders_standardized;
CREATE TABLE stg_orders_standardized AS
SELECT
    raw_row_id,
    TRIM(order_id) AS order_id,
    TRIM(customer_id) AS customer_id,
    TRIM(store_id) AS store_id,
    TRIM(rider_id) AS rider_id,
    city AS city_raw,
    CASE LOWER(TRIM(city))
        WHEN 'bengaluru' THEN 'Bengaluru'
        WHEN 'bangalore' THEN 'Bengaluru'
        WHEN 'blr'       THEN 'Bengaluru'
        WHEN 'mumbai'    THEN 'Mumbai'
        WHEN 'bombay'    THEN 'Mumbai'
        WHEN 'mum'       THEN 'Mumbai'
        WHEN 'gurugram'  THEN 'Gurugram'
        WHEN 'gurgaon'   THEN 'Gurugram'
        WHEN 'ggn'       THEN 'Gurugram'
        WHEN 'hyderabad' THEN 'Hyderabad'
        WHEN 'hyd'       THEN 'Hyderabad'
        ELSE TRIM(city)
    END AS city,
    CASE WHEN city != CASE LOWER(TRIM(city))
        WHEN 'bengaluru' THEN 'Bengaluru'
        WHEN 'bangalore' THEN 'Bengaluru'
        WHEN 'blr'       THEN 'Bengaluru'
        WHEN 'mumbai'    THEN 'Mumbai'
        WHEN 'bombay'    THEN 'Mumbai'
        WHEN 'mum'       THEN 'Mumbai'
        WHEN 'gurugram'  THEN 'Gurugram'
        WHEN 'gurgaon'   THEN 'Gurugram'
        WHEN 'ggn'       THEN 'Gurugram'
        WHEN 'hyderabad' THEN 'Hyderabad'
        WHEN 'hyd'       THEN 'Hyderabad'
        ELSE TRIM(city)
    END THEN 1 ELSE 0 END AS was_city_dirty,
    created_at AS created_at_raw,
    TRIM(source_system) AS source_system,
    CASE WHEN created_at LIKE '%Z' THEN 1 ELSE 0 END AS is_utc_raw,
    -- Convert legacy_pos ISO-8601 UTC ('...Z') -> IST (+05:30); keep app naive IST as-is.
    -- Proof: 100% of post-launch UTC delivered rows align with promised_minutes (15m=night, 10m=day).
    CASE
        WHEN created_at LIKE '%Z' THEN datetime(created_at, '+5 hours', '+30 minutes')
        ELSE datetime(created_at)
    END AS created_at_ist,
    CASE
        WHEN created_at LIKE '%Z' THEN CAST(strftime('%H', datetime(created_at)) AS INTEGER)
        ELSE CAST(strftime('%H', datetime(created_at)) AS INTEGER)
    END AS raw_hour,
    UPPER(TRIM(status)) AS status,
    CAST(gmv AS REAL) AS gmv,
    CAST(discount AS REAL) AS discount,
    CAST(delivery_fee AS REAL) AS delivery_fee,
    NULLIF(TRIM(COALESCE(promo_code, '')), '') AS promo_code,
    CAST(promised_minutes AS INTEGER) AS promised_minutes,
    CASE
        WHEN TRIM(COALESCE(delivered_minutes, '')) = '' THEN NULL
        ELSE CAST(delivered_minutes AS REAL)
    END AS delivered_minutes,
    CASE WHEN LOWER(TRIM(COALESCE(is_test, 'false'))) IN ('true', '1') THEN 1 ELSE 0 END AS is_test
FROM raw_orders;

-- Deduplicate on order_id AFTER normalizing city & UTC->IST (0 pairs conflict after canonicalization)
DROP TABLE IF EXISTS stg_orders_dedup;
CREATE TABLE stg_orders_dedup AS
WITH ranked AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY
                CASE WHEN source_system = 'app' THEN 0 ELSE 1 END,
                was_city_dirty ASC,
                raw_row_id ASC
        ) AS rn_order_id
    FROM stg_orders_standardized
)
SELECT
    raw_row_id, order_id, customer_id, store_id, rider_id,
    city_raw, city, was_city_dirty, created_at_raw, source_system,
    is_utc_raw, created_at_ist, raw_hour, status, gmv, discount,
    delivery_fee, promo_code, promised_minutes, delivered_minutes, is_test
FROM ranked
WHERE rn_order_id = 1;

-- Remove internal QA/test orders (is_test = 1; all C_TEST_QA, ₹1 GMV)
DROP TABLE IF EXISTS stg_orders_no_test;
CREATE TABLE stg_orders_no_test AS
SELECT *
FROM stg_orders_dedup
WHERE is_test = 0;

CREATE INDEX IF NOT EXISTS idx_no_test_oid ON stg_orders_no_test(order_id);
CREATE INDEX IF NOT EXISTS idx_no_test_status ON stg_orders_no_test(status);

-- Separate refunds (negative GMV rows with '-R' suffix) and normalize base order_id
DROP TABLE IF EXISTS clean_refunds;
CREATE TABLE clean_refunds AS
SELECT
    order_id AS refund_order_id,
    REPLACE(order_id, '-R', '') AS order_id,
    created_at_ist AS refunded_at_ist,
    -gmv AS refund_gmv,
    source_system AS refund_source_system,
    is_utc_raw AS refund_is_utc_raw
FROM stg_orders_no_test
WHERE status = 'REFUNDED';

CREATE UNIQUE INDEX IF NOT EXISTS idx_clean_refunds_oid ON clean_refunds(order_id);

-- Separate cancelled orders (excluded from delivered KPIs, preserved for funnel reporting)
DROP TABLE IF EXISTS clean_cancelled_orders;
CREATE TABLE clean_cancelled_orders AS
SELECT
    o.order_id,
    o.customer_id,
    o.store_id,
    o.rider_id,
    o.city,
    o.created_at_ist,
    date(o.created_at_ist) AS order_date_ist,
    CAST(strftime('%H', o.created_at_ist) AS INTEGER) AS hour_ist,
    CASE WHEN CAST(strftime('%H', o.created_at_ist) AS INTEGER) < 4 THEN 1 ELSE 0 END AS is_night,
    CASE WHEN o.created_at_ist >= '2026-09-28 00:00:00' THEN 1 ELSE 0 END AS is_post_launch,
    1 + CAST((julianday(date(o.created_at_ist)) - julianday('2026-08-03')) / 7 AS INTEGER) AS week_num,
    o.gmv,
    o.discount,
    o.delivery_fee,
    COALESCE(o.promo_code, 'NONE') AS promo_code,
    e.experiment_group
FROM stg_orders_no_test o
LEFT JOIN raw_experiment e ON o.customer_id = e.customer_id
WHERE o.status = 'CANCELLED';

-- Clean delivered base orders joined to refunds (by original order_id!) & dimensions
DROP TABLE IF EXISTS clean_delivered_base;
CREATE TABLE clean_delivered_base AS
SELECT
    o.order_id,
    o.customer_id,
    o.store_id,
    o.rider_id,
    o.city,
    o.created_at_ist,
    date(o.created_at_ist) AS order_date_ist,
    CAST(strftime('%H', o.created_at_ist) AS INTEGER) AS hour_ist,
    CAST(strftime('%w', o.created_at_ist) AS INTEGER) AS dow_num, -- 0=Sun..6=Sat
    CASE CAST(strftime('%w', o.created_at_ist) AS INTEGER)
        WHEN 0 THEN 'Sun' WHEN 1 THEN 'Mon' WHEN 2 THEN 'Tue'
        WHEN 3 THEN 'Wed' WHEN 4 THEN 'Thu' WHEN 5 THEN 'Fri'
        ELSE 'Sat'
    END AS dow_name,
    1 + CAST((julianday(date(o.created_at_ist)) - julianday('2026-08-03')) / 7 AS INTEGER) AS week_num,
    date('2026-08-03', '+' || (CAST((julianday(date(o.created_at_ist)) - julianday('2026-08-03')) / 7 AS INTEGER) * 7) || ' days') AS week_start_date,
    CASE WHEN CAST(strftime('%H', o.created_at_ist) AS INTEGER) < 4 THEN 1 ELSE 0 END AS is_night,
    CASE WHEN CAST(strftime('%H', o.created_at_ist) AS INTEGER) < 4 THEN 'Night' ELSE 'Day' END AS day_night,
    CASE
        WHEN CAST(strftime('%H', o.created_at_ist) AS INTEGER) BETWEEN 0 AND 3  THEN '00:00-03:59 (Night)'
        WHEN CAST(strftime('%H', o.created_at_ist) AS INTEGER) BETWEEN 4 AND 5  THEN '04:00-05:59 (Early AM)'
        WHEN CAST(strftime('%H', o.created_at_ist) AS INTEGER) BETWEEN 6 AND 11 THEN '06:00-11:59 (Morning)'
        WHEN CAST(strftime('%H', o.created_at_ist) AS INTEGER) BETWEEN 12 AND 17 THEN '12:00-17:59 (Afternoon)'
        WHEN CAST(strftime('%H', o.created_at_ist) AS INTEGER) BETWEEN 18 AND 21 THEN '18:00-21:59 (Evening Peak)'
        ELSE '22:00-23:59 (Late Evening)'
    END AS hour_band,
    CASE WHEN o.created_at_ist >= '2026-09-28 00:00:00' THEN 1 ELSE 0 END AS is_post_launch,
    CASE
        WHEN o.created_at_ist >= '2026-09-28 00:00:00' THEN 'Post-Launch (W9-W16)'
        ELSE 'Pre-Launch (W1-W8)'
    END AS period_label,
    o.source_system,
    o.is_utc_raw,
    o.gmv,
    o.discount,
    o.delivery_fee,
    COALESCE(o.promo_code, 'NONE') AS promo_code,
    o.promised_minutes,
    o.delivered_minutes,
    CASE WHEN o.delivered_minutes <= o.promised_minutes THEN 1 ELSE 0 END AS is_on_time,
    CASE WHEN r.order_id IS NOT NULL THEN 1 ELSE 0 END AS is_refunded,
    COALESCE(r.refund_gmv, 0.0) AS refund_gmv,
    o.gmv - COALESCE(r.refund_gmv, 0.0) AS net_gmv,
    r.refunded_at_ist,
    c.signup_date,
    CASE WHEN LOWER(TRIM(CAST(s.night_enabled AS TEXT))) IN ('true', '1') THEN 1 ELSE 0 END AS night_enabled,
    e.experiment_group,
    e.assigned_at
FROM stg_orders_no_test o
LEFT JOIN clean_refunds r ON o.order_id = r.order_id
LEFT JOIN raw_customers c ON o.customer_id = c.customer_id
LEFT JOIN raw_stores s ON o.store_id = s.store_id
LEFT JOIN raw_experiment e ON o.customer_id = e.customer_id
WHERE o.status = 'DELIVERED';

CREATE INDEX IF NOT EXISTS idx_base_post_night ON clean_delivered_base(is_post_launch, is_night);
CREATE INDEX IF NOT EXISTS idx_base_store_date ON clean_delivered_base(store_id, order_date_ist);
CREATE INDEX IF NOT EXISTS idx_base_cust ON clean_delivered_base(customer_id);
