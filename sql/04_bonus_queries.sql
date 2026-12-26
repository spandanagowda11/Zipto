-- =============================================================================
-- Zippto Night Owl v1.1 — 04_bonus_queries.sql (SQLite SQL)
-- User-level panel for Experiment Readout (M4), Halo/Habit analysis (Bonus),
-- and daily night demand view for 4-week forecasting (Bonus).
-- =============================================================================

DROP TABLE IF EXISTS user_level_panel;
CREATE TABLE user_level_panel AS
WITH pre_day AS (
    SELECT
        customer_id,
        COUNT(*) AS pre_day_orders,
        SUM(gmv) AS pre_day_gmv,
        SUM(variable_cm) AS pre_day_vcm
    FROM clean_orders_enriched
    WHERE is_post_launch = 0 AND is_night = 0
    GROUP BY customer_id
),
post_day AS (
    SELECT
        customer_id,
        COUNT(*) AS post_day_orders,
        SUM(gmv) AS post_day_gmv,
        SUM(variable_cm) AS post_day_vcm
    FROM clean_orders_enriched
    WHERE is_post_launch = 1 AND is_night = 0
    GROUP BY customer_id
),
post_night AS (
    SELECT
        customer_id,
        COUNT(*) AS post_night_orders,
        SUM(gmv) AS post_night_gmv,
        SUM(delivery_fee) AS post_night_fee,
        SUM(discount) AS post_night_discount,
        SUM(refund_gmv) AS post_night_refund_gmv,
        SUM(variable_cm) AS post_night_vcm,
        SUM(contribution_margin) AS post_night_cm,
        MIN(week_num) AS first_night_week
    FROM clean_orders_enriched
    WHERE is_post_launch = 1 AND is_night = 1
    GROUP BY customer_id
)
SELECT
    e.customer_id,
    e.experiment_group,
    c.city,
    c.signup_date,
    CAST(julianday('2026-09-28') - julianday(c.signup_date) AS INTEGER) AS tenure_days_at_launch,
    COALESCE(pd.pre_day_orders, 0) AS pre_day_orders,
    COALESCE(pd.pre_day_gmv, 0.0) AS pre_day_gmv,
    COALESCE(pd.pre_day_vcm, 0.0) AS pre_day_vcm,
    COALESCE(od.post_day_orders, 0) AS post_day_orders,
    COALESCE(od.post_day_gmv, 0.0) AS post_day_gmv,
    COALESCE(od.post_day_vcm, 0.0) AS post_day_vcm,
    COALESCE(on_.post_night_orders, 0) AS post_night_orders,
    CASE WHEN COALESCE(on_.post_night_orders, 0) >= 1 THEN 1 ELSE 0 END AS converted_night,
    CASE WHEN COALESCE(on_.post_night_orders, 0) >= 2 THEN 1 ELSE 0 END AS repeat_night,
    COALESCE(on_.post_night_gmv, 0.0) AS post_night_gmv,
    COALESCE(on_.post_night_fee, 0.0) AS post_night_fee,
    COALESCE(on_.post_night_discount, 0.0) AS post_night_discount,
    COALESCE(on_.post_night_refund_gmv, 0.0) AS post_night_refund_gmv,
    COALESCE(on_.post_night_vcm, 0.0) AS post_night_vcm,
    COALESCE(on_.post_night_cm, 0.0) AS post_night_cm,
    COALESCE(od.post_day_orders, 0) + COALESCE(on_.post_night_orders, 0) AS post_total_orders,
    COALESCE(od.post_day_vcm, 0.0) + COALESCE(on_.post_night_vcm, 0.0) AS post_total_vcm,
    COALESCE(od.post_day_vcm, 0.0) + COALESCE(on_.post_night_cm, 0.0) AS post_total_cm,
    on_.first_night_week
FROM raw_experiment e
JOIN raw_customers c ON e.customer_id = c.customer_id
LEFT JOIN pre_day pd ON e.customer_id = pd.customer_id
LEFT JOIN post_day od ON e.customer_id = od.customer_id
LEFT JOIN post_night on_ ON e.customer_id = on_.customer_id;

DROP VIEW IF EXISTS vw_daily_night_demand;
CREATE VIEW vw_daily_night_demand AS
SELECT
    order_date_ist AS date,
    week_num,
    dow_num,
    dow_name,
    COUNT(*) AS night_orders,
    SUM(CASE WHEN city = 'Bengaluru' THEN 1 ELSE 0 END) AS orders_bengaluru,
    SUM(CASE WHEN city = 'Mumbai' THEN 1 ELSE 0 END) AS orders_mumbai,
    SUM(CASE WHEN city = 'Gurugram' THEN 1 ELSE 0 END) AS orders_gurugram,
    SUM(CASE WHEN city = 'Hyderabad' THEN 1 ELSE 0 END) AS orders_hyderabad,
    SUM(CASE WHEN experiment_group = 'free_delivery' THEN 1 ELSE 0 END) AS orders_free_delivery,
    SUM(CASE WHEN experiment_group = 'control' THEN 1 ELSE 0 END) AS orders_control,
    ROUND(SUM(gmv), 2) AS night_gmv,
    ROUND(SUM(variable_cm), 2) AS night_variable_cm
FROM clean_orders_enriched
WHERE is_post_launch = 1 AND is_night = 1
GROUP BY order_date_ist, week_num, dow_num, dow_name
ORDER BY order_date_ist;
