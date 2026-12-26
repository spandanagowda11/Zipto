-- =============================================================================
-- Zippto Night Owl v1.1 — 02_unit_economics.sql (SQLite SQL)
-- Builds the full 16 night-enabled stores x 56 nights = 896 store-nights grid
-- (preserving zero-order store-nights structurally via CROSS JOIN) and computes
-- exact contribution margin build-up plus refund sensitivity columns.
-- =============================================================================

DROP TABLE IF EXISTS store_nights;
CREATE TABLE store_nights AS
WITH RECURSIVE night_dates(night_date) AS (
    SELECT '2026-09-28'
    UNION ALL
    SELECT date(night_date, '+1 day')
    FROM night_dates
    WHERE night_date < '2026-11-22'
),
night_stores AS (
    SELECT store_id, city
    FROM raw_stores
    WHERE LOWER(TRIM(CAST(night_enabled AS TEXT))) IN ('true', '1')
),
grid AS (
    SELECT
        ns.store_id,
        ns.city,
        nd.night_date,
        1 + CAST((julianday(nd.night_date) - julianday('2026-08-03')) / 7 AS INTEGER) AS week_num,
        (SELECT night_store_cost_per_store_per_night_inr FROM raw_cost_sheet) AS fixed_night_store_cost
    FROM night_stores ns
    CROSS JOIN night_dates nd
),
actuals AS (
    SELECT
        store_id,
        order_date_ist AS night_date,
        COUNT(*) AS night_orders_cnt,
        SUM(gmv) AS night_gmv,
        SUM(refund_gmv) AS night_refund_gmv
    FROM clean_delivered_base
    WHERE is_post_launch = 1 AND is_night = 1
    GROUP BY store_id, order_date_ist
)
SELECT
    g.store_id,
    g.city,
    g.night_date,
    g.week_num,
    g.fixed_night_store_cost,
    COALESCE(a.night_orders_cnt, 0) AS night_orders_cnt,
    COALESCE(a.night_gmv, 0.0) AS night_gmv,
    COALESCE(a.night_refund_gmv, 0.0) AS night_refund_gmv,
    CASE
        WHEN COALESCE(a.night_orders_cnt, 0) > 0
            THEN g.fixed_night_store_cost * 1.0 / a.night_orders_cnt
        ELSE NULL
    END AS store_cost_per_order,
    CASE WHEN COALESCE(a.night_orders_cnt, 0) = 0 THEN 1 ELSE 0 END AS is_zero_order_store_night
FROM grid g
LEFT JOIN actuals a
    ON g.store_id = a.store_id AND g.night_date = a.night_date
ORDER BY g.night_date, g.store_id;

CREATE UNIQUE INDEX IF NOT EXISTS idx_sn_pk ON store_nights(store_id, night_date);

-- Enriched delivered orders with exact margin & sensitivity components
DROP TABLE IF EXISTS clean_orders_enriched;
CREATE TABLE clean_orders_enriched AS
WITH params AS (
    SELECT * FROM raw_cost_sheet LIMIT 1
)
SELECT
    o.*,
    p.gross_margin_on_goods,
    (o.gmv - o.discount) AS gmv_after_discount,
    p.gross_margin_on_goods * (o.gmv - o.discount) AS goods_gross_margin,
    p.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee AS net_revenue,
    p.gross_margin_on_goods * (o.gmv - o.discount - o.refund_gmv) + o.delivery_fee AS net_revenue_after_refund_adj,
    cr.rider_cost_per_order AS rider_cost,
    p.packaging_cost_per_order AS packaging_cost,
    CASE
        WHEN o.is_post_launch = 1 AND o.is_night = 1 THEN COALESCE(sn.store_cost_per_order, 0.0)
        ELSE 0.0
    END AS night_store_cost_alloc,
    -- Variable CM (ex-fixed night store cost; right causal metric for A/B fee test)
    (p.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee)
        - cr.rider_cost_per_order
        - p.packaging_cost_per_order AS variable_cm,
    -- Fully-loaded CM (exact cost_sheet.json definition; matches Q6 / M2)
    (p.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee)
        - cr.rider_cost_per_order
        - p.packaging_cost_per_order
        - CASE WHEN o.is_post_launch = 1 AND o.is_night = 1 THEN COALESCE(sn.store_cost_per_order, 0.0) ELSE 0.0 END
        AS contribution_margin,
    -- Sensitivity 1: Deducts 22% goods margin clawback on refunded GMV
    (p.gross_margin_on_goods * (o.gmv - o.discount - o.refund_gmv) + o.delivery_fee)
        - cr.rider_cost_per_order
        - p.packaging_cost_per_order
        - CASE WHEN o.is_post_launch = 1 AND o.is_night = 1 THEN COALESCE(sn.store_cost_per_order, 0.0) ELSE 0.0 END
        AS cm_refund_margin_adj,
    -- Sensitivity 2: Worst-case unrecovered 100% refund spoilage/COGS loss
    (p.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee - o.refund_gmv)
        - cr.rider_cost_per_order
        - p.packaging_cost_per_order
        - CASE WHEN o.is_post_launch = 1 AND o.is_night = 1 THEN COALESCE(sn.store_cost_per_order, 0.0) ELSE 0.0 END
        AS cm_full_refund_loss
FROM clean_delivered_base o
CROSS JOIN params p
LEFT JOIN raw_cost_rider cr
    ON o.hour_ist = cr.hour_ist
LEFT JOIN store_nights sn
    ON o.is_post_launch = 1 AND o.is_night = 1
    AND o.store_id = sn.store_id
    AND o.order_date_ist = sn.night_date;

CREATE INDEX IF NOT EXISTS idx_enr_post_night ON clean_orders_enriched(is_post_launch, is_night);
CREATE INDEX IF NOT EXISTS idx_enr_city_week ON clean_orders_enriched(city, week_num);
CREATE INDEX IF NOT EXISTS idx_enr_exp ON clean_orders_enriched(experiment_group);
CREATE INDEX IF NOT EXISTS idx_enr_cust ON clean_orders_enriched(customer_id);

-- View: Unit economics by hour band (since launch)
DROP VIEW IF EXISTS vw_unit_economics_hour_band;
CREATE VIEW vw_unit_economics_hour_band AS
WITH night_fixed AS (
    SELECT SUM(fixed_night_store_cost) AS total_fixed_night_cost
    FROM store_nights
)
SELECT
    o.hour_band,
    o.day_night,
    COUNT(*) AS orders,
    ROUND(AVG(o.gmv), 2) AS aov,
    ROUND(AVG(o.discount), 2) AS avg_discount,
    ROUND(AVG(o.goods_gross_margin), 2) AS avg_goods_gm,
    ROUND(AVG(o.delivery_fee), 2) AS avg_delivery_fee,
    ROUND(AVG(o.net_revenue), 2) AS avg_net_revenue,
    ROUND(AVG(o.rider_cost), 2) AS avg_rider_cost,
    ROUND(AVG(o.packaging_cost), 2) AS avg_packaging_cost,
    ROUND(
        CASE WHEN o.day_night = 'Night'
             THEN (SELECT total_fixed_night_cost FROM night_fixed) * 1.0 / COUNT(*)
             ELSE 0.0
        END, 2
    ) AS avg_night_store_cost,
    ROUND(AVG(o.variable_cm), 2) AS avg_variable_cm,
    ROUND(
        (SUM(o.variable_cm) - CASE WHEN o.day_night = 'Night' THEN (SELECT total_fixed_night_cost FROM night_fixed) ELSE 0.0 END) / COUNT(*),
        2
    ) AS avg_contribution_margin,
    ROUND(SUM(o.contribution_margin), 2) AS total_cm,
    ROUND(100.0 * AVG(o.is_on_time), 2) AS on_time_pct,
    ROUND(100.0 * SUM(o.refund_gmv) / SUM(o.gmv), 2) AS refund_rate_pct
FROM clean_orders_enriched o
WHERE o.is_post_launch = 1
GROUP BY o.hour_band, o.day_night
ORDER BY MIN(o.hour_ist);

-- View: Unit economics by city x day/night (since launch)
DROP VIEW IF EXISTS vw_unit_economics_city;
CREATE VIEW vw_unit_economics_city AS
WITH night_fixed AS (
    SELECT city, SUM(fixed_night_store_cost) AS fixed_night_cost
    FROM store_nights
    GROUP BY city
),
orders_agg AS (
    SELECT
        city,
        day_night,
        COUNT(*) AS orders,
        SUM(gmv) AS gmv,
        SUM(refund_gmv) AS refund_gmv,
        SUM(discount) AS discount,
        SUM(goods_gross_margin) AS goods_gm,
        SUM(delivery_fee) AS delivery_fee,
        SUM(net_revenue) AS net_revenue,
        SUM(rider_cost) AS rider_cost,
        SUM(packaging_cost) AS packaging_cost,
        SUM(variable_cm) AS variable_cm,
        SUM(cm_refund_margin_adj) AS total_cm_refund_margin_adj,
        SUM(cm_full_refund_loss) AS total_cm_full_refund_loss,
        AVG(is_on_time) AS on_time_rate
    FROM clean_orders_enriched
    WHERE is_post_launch = 1
    GROUP BY city, day_night
)
SELECT
    o.city,
    o.day_night,
    o.orders,
    ROUND(o.gmv, 2) AS gmv,
    ROUND(o.gmv - o.refund_gmv, 2) AS net_gmv,
    ROUND(o.gmv / o.orders, 2) AS aov,
    ROUND(o.discount / o.orders, 2) AS avg_discount,
    ROUND(o.goods_gm / o.orders, 2) AS avg_goods_gm,
    ROUND(o.delivery_fee / o.orders, 2) AS avg_delivery_fee,
    ROUND(o.net_revenue / o.orders, 2) AS avg_net_revenue,
    ROUND(o.rider_cost / o.orders, 2) AS avg_rider_cost,
    ROUND(o.packaging_cost / o.orders, 2) AS avg_packaging_cost,
    ROUND(CASE WHEN o.day_night = 'Night' THEN nf.fixed_night_cost * 1.0 / o.orders ELSE 0.0 END, 2) AS avg_night_store_cost,
    ROUND(o.variable_cm / o.orders, 2) AS avg_variable_cm,
    ROUND((o.variable_cm - CASE WHEN o.day_night = 'Night' THEN nf.fixed_night_cost ELSE 0.0 END) / o.orders, 2) AS avg_contribution_margin,
    ROUND(o.variable_cm - CASE WHEN o.day_night = 'Night' THEN nf.fixed_night_cost ELSE 0.0 END, 2) AS total_cm,
    ROUND(o.total_cm_refund_margin_adj / o.orders, 2) AS avg_cm_refund_margin_adj,
    ROUND(o.total_cm_full_refund_loss / o.orders, 2) AS avg_cm_full_refund_loss,
    ROUND(100.0 * o.on_time_rate, 2) AS on_time_pct,
    ROUND(100.0 * o.refund_gmv / o.gmv, 2) AS refund_rate_pct
FROM orders_agg o
LEFT JOIN night_fixed nf ON o.city = nf.city
ORDER BY o.day_night DESC, avg_contribution_margin ASC;
