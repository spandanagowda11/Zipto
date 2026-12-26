-- =============================================================================
-- Zippto Night Owl v1.1 — 03_business_questions.sql (SQLite SQL)
-- Exact queries for all 12 mandatory business questions (M3).
-- Night = 00:00-03:59:59 IST | Since launch = >= 2026-09-28 00:00:00 IST
-- =============================================================================

-- [Q1] How many delivered orders are there after cleaning (all 16 weeks)?
SELECT COUNT(*) AS delivered_orders_all_16w
FROM clean_orders_enriched;

-- [Q2] Net GMV (GMV minus refunds) by city since launch, ranked.
SELECT
    RANK() OVER (ORDER BY SUM(net_gmv) DESC) AS rank,
    city,
    COUNT(*) AS orders,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(SUM(refund_gmv), 2) AS refunded_gmv,
    ROUND(SUM(net_gmv), 2) AS net_gmv
FROM clean_orders_enriched
WHERE is_post_launch = 1
GROUP BY city
ORDER BY net_gmv DESC;

-- [Q3] Share of orders since launch that are night orders (%).
SELECT
    SUM(is_night) AS night_orders,
    COUNT(*) AS total_orders,
    ROUND(100.0 * SUM(is_night) / COUNT(*), 4) AS night_order_share_pct
FROM clean_orders_enriched
WHERE is_post_launch = 1;

-- [Q4] Average order value (GMV) of night and day orders since launch.
SELECT
    day_night,
    COUNT(*) AS orders,
    ROUND(SUM(gmv), 2) AS total_gmv,
    ROUND(AVG(gmv), 2) AS aov_gmv
FROM clean_orders_enriched
WHERE is_post_launch = 1
GROUP BY day_night
ORDER BY day_night DESC;

-- [Q5] On-time % (delivered within promised minutes) for night and day orders since launch.
SELECT
    day_night,
    SUM(is_on_time) AS on_time_orders,
    COUNT(*) AS total_orders,
    ROUND(100.0 * AVG(is_on_time), 4) AS on_time_pct
FROM clean_orders_enriched
WHERE is_post_launch = 1
GROUP BY day_night
ORDER BY day_night DESC;

-- [Q6] Contribution margin per order for night and day orders since launch
-- (net revenue after discounts, minus rider, packaging and night store cost,
-- including store-nights with no orders via store_nights CROSS JOIN).
WITH night_fixed AS (
    SELECT SUM(fixed_night_store_cost) AS total_fixed_night_store_cost
    FROM store_nights
),
agg AS (
    SELECT
        day_night,
        COUNT(*) AS orders,
        SUM(net_revenue) AS total_net_revenue,
        SUM(rider_cost) AS total_rider_cost,
        SUM(packaging_cost) AS total_packaging_cost,
        SUM(variable_cm) AS total_variable_cm
    FROM clean_orders_enriched
    WHERE is_post_launch = 1
    GROUP BY day_night
)
SELECT
    a.day_night,
    a.orders,
    ROUND(a.total_net_revenue / a.orders, 2) AS avg_net_revenue,
    ROUND(a.total_rider_cost / a.orders, 2) AS avg_rider_cost,
    ROUND(a.total_packaging_cost / a.orders, 2) AS avg_packaging_cost,
    ROUND(
        CASE WHEN a.day_night = 'Night'
             THEN nf.total_fixed_night_store_cost / a.orders
             ELSE 0.0
        END, 2
    ) AS avg_night_store_cost,
    ROUND(a.total_variable_cm / a.orders, 2) AS avg_variable_cm,
    ROUND(
        (a.total_variable_cm - CASE WHEN a.day_night = 'Night' THEN nf.total_fixed_night_store_cost ELSE 0.0 END) / a.orders,
        2
    ) AS contribution_margin_per_order,
    ROUND(
        a.total_variable_cm - CASE WHEN a.day_night = 'Night' THEN nf.total_fixed_night_store_cost ELSE 0.0 END,
        2
    ) AS total_contribution_margin
FROM agg a
CROSS JOIN night_fixed nf
ORDER BY a.day_night DESC;

-- [Q7] Which city has the most negative contribution margin per night order?
WITH city_night_fixed AS (
    SELECT city, SUM(fixed_night_store_cost) AS fixed_night_cost
    FROM store_nights
    GROUP BY city
),
city_orders AS (
    SELECT
        city,
        COUNT(*) AS night_orders,
        SUM(variable_cm) AS total_variable_cm
    FROM clean_orders_enriched
    WHERE is_post_launch = 1 AND is_night = 1
    GROUP BY city
)
SELECT
    co.city,
    co.night_orders,
    ROUND(co.total_variable_cm / co.night_orders, 2) AS avg_variable_cm,
    ROUND(cnf.fixed_night_cost / co.night_orders, 2) AS avg_night_store_cost,
    ROUND((co.total_variable_cm - cnf.fixed_night_cost) / co.night_orders, 2) AS contribution_margin_per_night_order,
    ROUND(co.total_variable_cm - cnf.fixed_night_cost, 2) AS total_night_cm
FROM city_orders co
JOIN city_night_fixed cnf ON co.city = cnf.city
ORDER BY contribution_margin_per_night_order ASC;

-- [Q8] Night repeat rate: of customers with >=1 night order since launch, % placing >=2.
WITH cust_night AS (
    SELECT customer_id, COUNT(*) AS night_order_cnt
    FROM clean_orders_enriched
    WHERE is_post_launch = 1 AND is_night = 1
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS night_customers,
    SUM(CASE WHEN night_order_cnt >= 2 THEN 1 ELSE 0 END) AS repeat_night_customers,
    ROUND(100.0 * SUM(CASE WHEN night_order_cnt >= 2 THEN 1 ELSE 0 END) / COUNT(*), 4) AS night_repeat_rate_pct
FROM cust_night;

-- [Q9] Refund rate (refunded GMV as % of GMV) for night and day orders since launch.
SELECT
    day_night,
    ROUND(SUM(refund_gmv), 2) AS refunded_gmv,
    ROUND(SUM(gmv), 2) AS total_gmv,
    ROUND(100.0 * SUM(refund_gmv) / SUM(gmv), 4) AS refund_rate_pct,
    ROUND(100.0 * AVG(is_refunded), 4) AS refund_order_share_pct
FROM clean_orders_enriched
WHERE is_post_launch = 1
GROUP BY day_night
ORDER BY day_night DESC;

-- [Q10] How many duplicate order rows did you remove?
SELECT
    (SELECT COUNT(*) FROM raw_orders) AS raw_rows,
    (SELECT COUNT(*) FROM stg_orders_dedup) AS dedup_rows,
    (SELECT COUNT(*) FROM raw_orders) - (SELECT COUNT(*) FROM stg_orders_dedup) AS duplicate_rows_removed;

-- [Q11] How many raw rows have timestamps stamped in UTC?
SELECT
    COUNT(*) AS raw_utc_rows,
    SUM(CASE WHEN source_system = 'legacy_pos' THEN 1 ELSE 0 END) AS legacy_pos_rows,
    SUM(CASE WHEN (raw_hour < 4) != (CAST(strftime('%H', created_at_ist) AS INTEGER) < 4) THEN 1 ELSE 0 END) AS flipped_day_night_rows
FROM stg_orders_standardized
WHERE is_utc_raw = 1;

-- [Q12] Experiment: night orders per assigned user in free_delivery vs control since launch, and % lift.
WITH assigned AS (
    SELECT experiment_group, COUNT(*) AS assigned_users
    FROM raw_experiment
    GROUP BY experiment_group
),
night_orders AS (
    SELECT experiment_group, COUNT(*) AS night_orders
    FROM clean_orders_enriched
    WHERE is_post_launch = 1 AND is_night = 1
    GROUP BY experiment_group
),
summary AS (
    SELECT
        a.experiment_group,
        a.assigned_users,
        COALESCE(n.night_orders, 0) AS night_orders,
        COALESCE(n.night_orders, 0) * 1.0 / a.assigned_users AS night_orders_per_user
    FROM assigned a
    LEFT JOIN night_orders n ON a.experiment_group = n.experiment_group
)
SELECT
    experiment_group,
    assigned_users,
    night_orders,
    ROUND(night_orders_per_user, 6) AS night_orders_per_user,
    ROUND(
        100.0 * (
            (SELECT night_orders_per_user FROM summary WHERE experiment_group = 'free_delivery')
            / (SELECT night_orders_per_user FROM summary WHERE experiment_group = 'control')
            - 1.0
        ),
        4
    ) AS lift_pct_free_vs_control
FROM summary
ORDER BY experiment_group;
