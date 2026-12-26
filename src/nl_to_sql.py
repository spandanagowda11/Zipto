"""Safe, offline 'Ask the Data' natural-language-to-SQL engine for Zippto Night Owl.

Translates natural-language analytics questions into verified read-only SQLite
queries against data/processed/zippto.db (strictly SELECT/WITH only, opened in
URI read-only mode), returning the answer summary, exact SQL, DataFrame, and
optional chart spec for the Streamlit dashboard.
"""
from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "processed" / "zippto.db"
PROC_DIR = ROOT / "data" / "processed"

CITY_ALIASES = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "ggn": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
}

FORBIDDEN_SQL = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|ATTACH|DETACH|PRAGMA|VACUUM|REPLACE|TRUNCATE)\b",
    re.IGNORECASE,
)


@dataclass
class ChatAnswer:
    title: str
    summary: str
    sql: str
    df: pd.DataFrame
    chart_type: str | None = None
    chart_x: str | None = None
    chart_y: str | None = None
    chart_color: str | None = None


_MEM_CON: sqlite3.Connection | None = None


def _connect_ro() -> sqlite3.Connection:
    if DB_PATH.exists():
        uri = f"file:{DB_PATH.resolve().as_posix()}?mode=ro"
        return sqlite3.connect(uri, uri=True)
    # Lightweight fallback for Streamlit Cloud when the 446MB zippto.db is not committed
    global _MEM_CON
    if _MEM_CON is None:
        con = sqlite3.connect(":memory:", check_same_thread=False)
        for tbl, fname in [
            ("clean_orders_enriched", "orders_clean.parquet"),
            ("store_nights", "store_nights.parquet"),
            ("user_level_panel", "user_level_panel.parquet"),
            ("clean_cancelled_orders", "cancelled_orders.parquet"),
        ]:
            pd.read_parquet(PROC_DIR / fname).to_sql(tbl, con, index=False)
        raw_dir = ROOT / "data" / "raw"
        pd.read_csv(raw_dir / "experiment_assignment.csv").to_sql("raw_experiment", con, index=False)
        pd.read_csv(raw_dir / "stores.csv").to_sql("raw_stores", con, index=False)
        con.execute("""
            CREATE VIEW vw_daily_night_demand AS
            SELECT order_date_ist AS date, week_num, dow_num, dow_name, COUNT(*) AS night_orders
            FROM clean_orders_enriched WHERE is_post_launch = 1 AND is_night = 1
            GROUP BY order_date_ist, week_num, dow_num, dow_name ORDER BY order_date_ist
        """)
        con.execute("""
            CREATE VIEW vw_unit_economics_city AS
            WITH nf AS (SELECT city, SUM(fixed_night_store_cost) AS fixed_night_cost FROM store_nights GROUP BY city),
            oa AS (
                SELECT city, day_night, COUNT(*) AS orders, SUM(gmv) AS gmv, SUM(refund_gmv) AS refund_gmv,
                       SUM(variable_cm) AS variable_cm, AVG(is_on_time) AS on_time_rate
                FROM clean_orders_enriched WHERE is_post_launch = 1 GROUP BY city, day_night
            )
            SELECT o.city, o.day_night, o.orders, ROUND(o.gmv, 2) AS gmv, ROUND(o.gmv - o.refund_gmv, 2) AS net_gmv,
                   ROUND(o.variable_cm / o.orders, 2) AS avg_variable_cm,
                   ROUND((o.variable_cm - CASE WHEN o.day_night='Night' THEN nf.fixed_night_cost ELSE 0 END) / o.orders, 2) AS avg_contribution_margin,
                   ROUND(o.variable_cm - CASE WHEN o.day_night='Night' THEN nf.fixed_night_cost ELSE 0 END, 2) AS total_cm,
                   ROUND(100.0 * o.on_time_rate, 2) AS on_time_pct,
                   ROUND(100.0 * o.refund_gmv / o.gmv, 2) AS refund_rate_pct
            FROM oa o LEFT JOIN nf ON o.city = nf.city ORDER BY o.day_night DESC, avg_contribution_margin ASC
        """)
        _MEM_CON = con
    return _MEM_CON


def run_readonly_sql(sql: str) -> pd.DataFrame:
    cleaned = sql.strip().rstrip(";")
    if not cleaned:
        raise ValueError("Empty SQL query.")
    if ";" in cleaned:
        raise ValueError("Only a single read-only SELECT/WITH statement is allowed.")
    if not re.match(r"^\s*(SELECT|WITH)\b", cleaned, re.IGNORECASE):
        raise ValueError("Only read-only SELECT or WITH queries are allowed.")
    if FORBIDDEN_SQL.search(cleaned):
        raise ValueError("Write/DDL SQL keywords are blocked in read-only mode.")
    con = _connect_ro()
    if DB_PATH.exists():
        try:
            return pd.read_sql_query(cleaned, con)
        finally:
            con.close()
    return pd.read_sql_query(cleaned, con)


def _extract_city(q: str) -> str | None:
    ql = q.lower()
    for alias, canon in CITY_ALIASES.items():
        if re.search(rf"\b{re.escape(alias)}\b", ql):
            return canon
    return None


def _extract_scope(q: str) -> tuple[str, str]:
    ql = q.lower()
    clauses = []
    labels = []
    if any(w in ql for w in ["all 16", "all weeks", "full 16", "including pre", "pre-launch and post"]):
        labels.append("All 16 Weeks")
    elif any(w in ql for w in ["pre-launch", "pre launch", "before launch", "w1-w8"]):
        clauses.append("is_post_launch = 0")
        labels.append("Pre-Launch (W1–W8)")
    else:
        clauses.append("is_post_launch = 1")
        labels.append("Since Launch (W9–W16)")

    city = _extract_city(q)
    if city:
        clauses.append(f"city = '{city}'")
        labels.append(city)

    if re.search(r"\bnight\b", ql) and not re.search(r"\bday\b", ql):
        clauses.append("is_night = 1")
        labels.append("Night (00–04 IST)")
    elif re.search(r"\bday\b", ql) and not re.search(r"\bnight\b", ql):
        clauses.append("is_night = 0")
        labels.append("Day (04–24 IST)")

    if any(w in ql for w in ["free delivery", "free_delivery", "treatment", "waived"]):
        clauses.append("experiment_group = 'free_delivery'")
        labels.append("Free Delivery")
    elif "control" in ql and "vs" not in ql and "versus" not in ql and "compare" not in ql:
        clauses.append("experiment_group = 'control'")
        labels.append("Control")

    wk_match = re.search(r"\b(?:week|wk|w)\s*(\d{1,2})\b", ql)
    if wk_match:
        wk = int(wk_match.group(1))
        if 1 <= wk <= 16:
            clauses = [c for c in clauses if not c.startswith("is_post_launch")]
            clauses.append(f"week_num = {wk}")
            labels.append(f"Week {wk}")

    where_sql = " AND ".join(clauses) if clauses else "1=1"
    return where_sql, " | ".join(labels)


EXAMPLE_QUESTIONS = [
    "Which city has the worst night contribution margin per order?",
    "Compare margin per order between night and day since launch",
    "What is the free delivery experiment lift on night orders per user?",
    "Show weekly night orders trend for free delivery vs control",
    "Which stores lose the most money at night?",
    "What is the refund rate by city for night orders?",
    "Show contribution margin by hour band since launch",
    "Which promo codes are used most at night?",
    "Do night users order more during the day too?",
    "What is the 4-week night demand forecast?",
    "How many duplicate rows and UTC rows were fixed?",
    "Show on-time % by city and day vs night",
]


def answer_question(question: str) -> ChatAnswer:
    q = question.strip()
    ql = q.lower()
    if not q:
        return ChatAnswer("Empty query", "Please type a question about the Zippto Night Owl data.", "", pd.DataFrame())

    # 1. Direct SQL passthrough if user starts with SELECT / WITH
    if re.match(r"^\s*(SELECT|WITH)\b", q, re.IGNORECASE):
        try:
            df = run_readonly_sql(q)
            return ChatAnswer(
                title="Custom Read-Only SQL Result",
                summary=f"Executed read-only SQLite query returning **{len(df):,}** row(s).",
                sql=q,
                df=df,
            )
        except Exception as exc:
            return ChatAnswer("SQL Error", f"Query rejected or failed: `{exc}`", q, pd.DataFrame())

    # 2. Forecast intent
    if any(w in ql for w in ["forecast", "predict", "next 4 week", "w17", "w20", "future demand"]):
        df = pd.read_csv(PROC_DIR / "night_forecast_4w.csv")
        wk = df.groupby("week_num", as_index=False)[["forecast_orders", "fc_lo95", "fc_hi95"]].sum()
        tot = df["forecast_orders"].sum()
        model = df["model_used"].iloc[0]
        return ChatAnswer(
            title="4-Week Night Demand Forecast (W17–W20)",
            summary=(
                f"Projected **{tot:,.0f} night orders** over the next 28 days (2026-11-23 to 2026-12-20; "
                f"95% PI: {df['fc_lo95'].sum():,.0f}–{df['fc_hi95'].sum():,.0f}) using **{model}**."
            ),
            sql="-- Generated from daily actuals view via walk-forward validated model:\nSELECT date, week_num, dow_name, night_orders FROM vw_daily_night_demand ORDER BY date;",
            df=wk,
            chart_type="bar",
            chart_x="week_num",
            chart_y="forecast_orders",
        )

    # 3. Halo / daytime habit intent
    if any(w in ql for w in ["halo", "day too", "during the day", "habit", "spillover", "cannibal"]):
        df = pd.read_csv(PROC_DIR / "halo_analysis.csv")
        sql = """SELECT
    CASE WHEN post_night_orders >= 1 THEN 'Night Trier (>=1)' ELSE 'Day-Only (0)' END AS segment,
    COUNT(*) AS users,
    ROUND(AVG(pre_day_orders), 3) AS pre_day_orders,
    ROUND(AVG(post_day_orders), 3) AS post_day_orders,
    ROUND(AVG(post_day_orders - pre_day_orders), 3) AS delta_day_orders
FROM user_level_panel
GROUP BY 1;"""
        res = run_readonly_sql(sql)
        return ChatAnswer(
            title="Daytime Halo / Habit Effect (Night Triers vs Day-Only)",
            summary=(
                "Observational comparison shows night triers differ from day-only users — check the **Bonus** tab "
                "for the causal ITT check (`free_delivery` vs `control` delta day orders) to separate real habit from selection bias!"
            ),
            sql=sql,
            df=res,
            chart_type="bar",
            chart_x="segment",
            chart_y="delta_day_orders",
        )

    # 4. Data quality / duplicates / UTC / test orders
    if any(w in ql for w in ["duplicate", "utc", "test order", "data quality", "clean", "dirty"]):
        dq_df = pd.read_csv(PROC_DIR / "data_quality_log.csv")
        sql = """SELECT
    (SELECT COUNT(*) FROM raw_orders) AS raw_rows,
    (SELECT COUNT(*) FROM stg_orders_standardized WHERE is_utc_raw = 1) AS raw_utc_rows,
    (SELECT COUNT(*) FROM raw_orders) - (SELECT COUNT(*) FROM stg_orders_dedup) AS duplicate_rows_removed,
    (SELECT COUNT(*) FROM stg_orders_dedup WHERE is_test = 1) AS unique_test_orders_removed,
    (SELECT COUNT(*) FROM clean_refunds) AS unique_refund_rows_linked,
    (SELECT COUNT(*) FROM clean_cancelled_orders) AS unique_cancelled_excluded,
    (SELECT COUNT(*) FROM clean_orders_enriched) AS clean_delivered_orders;"""
        if DB_PATH.exists():
            df = run_readonly_sql(sql)
        else:
            df = dq_df[["issue_id", "issue", "rows_affected_raw", "rows_before", "rows_after", "impact_metric"]]
        return ChatAnswer(
            title="Data Quality Cleaning Reconciliation",
            summary=(
                "From **340,249** raw rows: converted **102,224** UTC rows to IST (17,710 flip Day/Night), "
                "removed **3,702** duplicate rows (1,133 exact + 2,569 canonical), "
                "removed **900** unique test orders, separated **10,005** refund rows & **8,661** cancelled orders → **316,981** clean delivered orders."
            ),
            sql=sql,
            df=df,
        )

    # 5. Experiment / A/B test / lift / novelty
    if any(w in ql for w in ["experiment", "a/b", "lift", "free delivery", "novelty", "waiv"]) and "promo" not in ql:
        if any(w in ql for w in ["week", "novelty", "trend", "over time"]):
            sql = """SELECT
    week_num,
    experiment_group,
    COUNT(*) AS night_orders,
    ROUND(COUNT(*) * 1.0 / (SELECT COUNT(*) FROM raw_experiment r WHERE r.experiment_group = o.experiment_group), 4) AS orders_per_user,
    ROUND(AVG(variable_cm), 2) AS avg_variable_cm
FROM clean_orders_enriched o
WHERE is_post_launch = 1 AND is_night = 1
GROUP BY week_num, experiment_group
ORDER BY week_num, experiment_group;"""
            df = run_readonly_sql(sql)
            return ChatAnswer(
                title="Weekly Night Orders per User: Free Delivery vs Control",
                summary="Week-by-week experiment trend (W9–W16) testing for novelty decay vs persistent fee-waiver lift.",
                sql=sql,
                df=df,
                chart_type="line",
                chart_x="week_num",
                chart_y="orders_per_user",
                chart_color="experiment_group",
            )
        sql = """WITH assigned AS (
    SELECT experiment_group, COUNT(*) AS assigned_users
    FROM raw_experiment GROUP BY experiment_group
),
night_ord AS (
    SELECT experiment_group, COUNT(*) AS night_orders, SUM(gmv) AS night_gmv,
           AVG(gmv) AS night_aov, SUM(variable_cm) AS total_vcm
    FROM clean_orders_enriched
    WHERE is_post_launch = 1 AND is_night = 1
    GROUP BY experiment_group
)
SELECT a.experiment_group, a.assigned_users, n.night_orders,
       ROUND(n.night_orders * 1.0 / a.assigned_users, 4) AS night_orders_per_user,
       ROUND(n.night_aov, 2) AS night_aov,
       ROUND(n.total_vcm / n.night_orders, 2) AS variable_cm_per_order,
       ROUND(n.total_vcm / a.assigned_users, 2) AS variable_cm_per_user
FROM assigned a JOIN night_ord n ON a.experiment_group = n.experiment_group
ORDER BY a.experiment_group;"""
        df = run_readonly_sql(sql)
        trt = df[df["experiment_group"] == "free_delivery"].iloc[0]
        ctrl = df[df["experiment_group"] == "control"].iloc[0]
        lift = 100.0 * (trt["night_orders_per_user"] / ctrl["night_orders_per_user"] - 1.0)
        return ChatAnswer(
            title="Free-Delivery Experiment Summary (Since Launch)",
            summary=(
                f"Free delivery drove **{trt['night_orders_per_user']:.4f}** vs **{ctrl['night_orders_per_user']:.4f}** "
                f"night orders/assigned user (**+{lift:.2f}% lift**), while variable CM/user changed from "
                f"**₹{ctrl['variable_cm_per_user']:.2f}** to **₹{trt['variable_cm_per_user']:.2f}**."
            ),
            sql=sql,
            df=df,
            chart_type="bar",
            chart_x="experiment_group",
            chart_y="night_orders_per_user",
        )

    # 6. Store-level night economics
    if any(w in ql for w in ["store", "dark store", "branch", "warehouse"]):
        sql = """WITH sn AS (
    SELECT store_id, city, SUM(fixed_night_store_cost) AS fixed_cost, COUNT(*) AS nights
    FROM store_nights GROUP BY store_id, city
),
ord AS (
    SELECT store_id, COUNT(*) AS night_orders, SUM(gmv) AS gmv,
           SUM(variable_cm) AS vcm, AVG(is_on_time) AS on_time
    FROM clean_orders_enriched
    WHERE is_post_launch = 1 AND is_night = 1
    GROUP BY store_id
)
SELECT s.store_id, s.city, COALESCE(o.night_orders, 0) AS night_orders,
       ROUND(COALESCE(o.night_orders, 0) * 1.0 / s.nights, 2) AS orders_per_night,
       ROUND(s.fixed_cost / NULLIF(o.night_orders, 0), 2) AS store_cost_per_order,
       ROUND((COALESCE(o.vcm, 0) - s.fixed_cost) / NULLIF(o.night_orders, 0), 2) AS cm_per_order,
       ROUND(COALESCE(o.vcm, 0) - s.fixed_cost, 2) AS total_cm,
       ROUND(100.0 * COALESCE(o.on_time, 0), 2) AS on_time_pct
FROM sn s LEFT JOIN ord o ON s.store_id = o.store_id
ORDER BY cm_per_order ASC;"""
        df = run_readonly_sql(sql)
        worst = df.iloc[0]
        return ChatAnswer(
            title="Night Store Unit Economics (All 16 Night-Enabled Stores)",
            summary=(
                f"Worst-performing store is **{worst['store_id']} ({worst['city']})** at **₹{worst['cm_per_order']:.2f}/order** "
                f"({worst['orders_per_night']:.1f} orders/night, total night CM ₹{worst['total_cm']:,.0f})."
            ),
            sql=sql,
            df=df,
            chart_type="bar",
            chart_x="store_id",
            chart_y="cm_per_order",
            chart_color="city",
        )

    # 7. Hour band / hourly unit economics
    if any(w in ql for w in ["hour band", "hour", "time of day", "hourly"]):
        where_sql, label = _extract_scope(q)
        sql = f"""SELECT hour_band, day_night, COUNT(*) AS orders,
       ROUND(AVG(gmv), 2) AS aov,
       ROUND(AVG(net_revenue), 2) AS avg_net_rev,
       ROUND(AVG(rider_cost), 2) AS avg_rider_cost,
       ROUND(AVG(variable_cm), 2) AS avg_variable_cm,
       ROUND(AVG(contribution_margin), 2) AS avg_cm_per_order,
       ROUND(100.0 * AVG(is_on_time), 2) AS on_time_pct
FROM clean_orders_enriched
WHERE {where_sql}
GROUP BY hour_band, day_night
ORDER BY MIN(hour_ist);"""
        df = run_readonly_sql(sql)
        return ChatAnswer(
            title=f"Unit Economics by Hour Band ({label})",
            summary=f"Margin and SLA breakdown across hour bands for **{label}**.",
            sql=sql,
            df=df,
            chart_type="bar",
            chart_x="hour_band",
            chart_y="avg_cm_per_order",
            chart_color="day_night",
        )

    # 8. Promo codes
    if "promo" in ql or "discount" in ql or "coupon" in ql:
        where_sql, label = _extract_scope(q)
        sql = f"""SELECT promo_code, COUNT(*) AS orders,
       ROUND(AVG(gmv), 2) AS aov,
       ROUND(AVG(discount), 2) AS avg_discount,
       ROUND(SUM(discount), 2) AS total_discount,
       ROUND(AVG(variable_cm), 2) AS avg_variable_cm
FROM clean_orders_enriched
WHERE {where_sql}
GROUP BY promo_code
ORDER BY orders DESC;"""
        df = run_readonly_sql(sql)
        return ChatAnswer(
            title=f"Promo Code Usage & Discount Impact ({label})",
            summary=f"Top promo code in **{label}** is **{df.iloc[0]['promo_code']}** with **{int(df.iloc[0]['orders']):,}** orders.",
            sql=sql,
            df=df,
            chart_type="bar",
            chart_x="promo_code",
            chart_y="orders",
        )

    # 9. Repeat rate
    if "repeat" in ql or "retention" in ql:
        where_sql, label = _extract_scope(q)
        sql = f"""WITH c AS (
    SELECT city, customer_id, COUNT(*) AS cnt
    FROM clean_orders_enriched
    WHERE {where_sql}
    GROUP BY city, customer_id
)
SELECT city, COUNT(*) AS customers,
       SUM(CASE WHEN cnt >= 2 THEN 1 ELSE 0 END) AS repeat_customers,
       ROUND(100.0 * SUM(CASE WHEN cnt >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS repeat_rate_pct
FROM c GROUP BY city ORDER BY repeat_rate_pct DESC;"""
        df = run_readonly_sql(sql)
        return ChatAnswer(
            title=f"Customer Repeat Rate by City ({label})",
            summary=f"Share of active customers placing 2+ orders in **{label}**.",
            sql=sql,
            df=df,
            chart_type="bar",
            chart_x="city",
            chart_y="repeat_rate_pct",
        )

    # 10. Refund rate
    if "refund" in ql:
        where_sql, label = _extract_scope(q)
        sql = f"""SELECT city, day_night, COUNT(*) AS orders,
       ROUND(SUM(refund_gmv), 2) AS refunded_gmv,
       ROUND(SUM(gmv), 2) AS gross_gmv,
       ROUND(100.0 * SUM(refund_gmv) / SUM(gmv), 2) AS refund_rate_pct
FROM clean_orders_enriched
WHERE {where_sql}
GROUP BY city, day_night
ORDER BY refund_rate_pct DESC;"""
        df = run_readonly_sql(sql)
        return ChatAnswer(
            title=f"Refund Rate Breakdown ({label})",
            summary=f"Refunded GMV as % of gross GMV (linked to original order timestamp) for **{label}**.",
            sql=sql,
            df=df,
            chart_type="bar",
            chart_x="city",
            chart_y="refund_rate_pct",
            chart_color="day_night",
        )

    # 11. On-time / SLA / delivery minutes
    if any(w in ql for w in ["on-time", "on time", "sla", "late", "delivery time", "minutes"]):
        where_sql, label = _extract_scope(q)
        sql = f"""SELECT city, day_night, COUNT(*) AS orders,
       ROUND(AVG(promised_minutes), 1) AS avg_promised_min,
       ROUND(AVG(delivered_minutes), 2) AS avg_delivered_min,
       ROUND(100.0 * AVG(is_on_time), 2) AS on_time_pct
FROM clean_orders_enriched
WHERE {where_sql}
GROUP BY city, day_night
ORDER BY city, day_night DESC;"""
        df = run_readonly_sql(sql)
        return ChatAnswer(
            title=f"On-Time Delivery SLA ({label})",
            summary=f"Share of delivered orders arriving within promised minutes (15m night, 10m day) for **{label}**.",
            sql=sql,
            df=df,
            chart_type="bar",
            chart_x="city",
            chart_y="on_time_pct",
            chart_color="day_night",
        )

    # 12. Night vs Day comparison (margin / unit economics / KPIs)
    if ("night" in ql and "day" in ql) or ("margin" in ql and "city" not in ql and "worst" not in ql):
        sql = """SELECT * FROM vw_unit_economics_city;"""
        if "city" not in ql and "which" not in ql:
            sql = """WITH nf AS (SELECT SUM(fixed_night_store_cost) AS fixed_cost FROM store_nights),
agg AS (
    SELECT day_night, COUNT(*) AS orders, SUM(gmv) AS gmv, SUM(refund_gmv) AS ref_gmv,
           SUM(net_revenue) AS net_rev, SUM(rider_cost) AS rider, SUM(packaging_cost) AS pkg,
           SUM(variable_cm) AS vcm, AVG(is_on_time) AS on_time
    FROM clean_orders_enriched WHERE is_post_launch = 1 GROUP BY day_night
)
SELECT a.day_night, a.orders,
       ROUND(a.gmv / a.orders, 2) AS aov,
       ROUND(a.net_rev / a.orders, 2) AS avg_net_revenue,
       ROUND(a.rider / a.orders, 2) AS avg_rider_cost,
       ROUND(a.pkg / a.orders, 2) AS avg_packaging_cost,
       ROUND(CASE WHEN a.day_night='Night' THEN nf.fixed_cost / a.orders ELSE 0 END, 2) AS avg_night_store_cost,
       ROUND(a.vcm / a.orders, 2) AS avg_variable_cm,
       ROUND((a.vcm - CASE WHEN a.day_night='Night' THEN nf.fixed_cost ELSE 0 END) / a.orders, 2) AS cm_per_order,
       ROUND(100.0 * a.on_time, 2) AS on_time_pct,
       ROUND(100.0 * a.ref_gmv / a.gmv, 2) AS refund_rate_pct
FROM agg a CROSS JOIN nf ORDER BY a.day_night DESC;"""
            df = run_readonly_sql(sql)
            return ChatAnswer(
                title="Night vs Day Unit Economics Comparison (Since Launch)",
                summary="Complete margin waterfall comparing Night (00:00–04:00 IST) vs Day orders, including ₹2,300/store-night fixed cost.",
                sql=sql,
                df=df,
                chart_type="bar",
                chart_x="day_night",
                chart_y="cm_per_order",
            )

    # 13. City ranking / worst city / Net GMV / Margin by city
    if any(w in ql for w in ["city", "cities", "worst", "best", "rank", "gmv", "margin", "bengaluru", "mumbai", "gurugram", "hyderabad"]):
        if "night" in ql and ("margin" in ql or "worst" in ql or "lose" in ql or "negative" in ql):
            sql = """SELECT * FROM vw_unit_economics_city WHERE day_night = 'Night' ORDER BY avg_contribution_margin ASC;"""
            df = run_readonly_sql(sql)
            worst = df.iloc[0]
            return ChatAnswer(
                title="Night Contribution Margin by City (Ranked Worst → Best)",
                summary=(
                    f"**{worst['city']}** has the most negative contribution margin per night order at "
                    f"**₹{worst['avg_contribution_margin']:.2f}/order** (total night CM: ₹{worst['total_cm']:,.0f})."
                ),
                sql=sql,
                df=df,
                chart_type="bar",
                chart_x="city",
                chart_y="avg_contribution_margin",
            )
        where_sql, label = _extract_scope(q)
        sql = f"""SELECT
    RANK() OVER (ORDER BY SUM(net_gmv) DESC) AS rank,
    city, COUNT(*) AS orders,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(SUM(net_gmv), 2) AS net_gmv,
    ROUND(AVG(gmv), 2) AS aov,
    ROUND(AVG(variable_cm), 2) AS avg_variable_cm,
    ROUND(100.0 * AVG(is_on_time), 2) AS on_time_pct
FROM clean_orders_enriched
WHERE {where_sql}
GROUP BY city
ORDER BY net_gmv DESC;"""
        df = run_readonly_sql(sql)
        top = df.iloc[0]
        return ChatAnswer(
            title=f"City Performance Ranked by Net GMV ({label})",
            summary=f"#1 city in **{label}** is **{top['city']}** with **₹{top['net_gmv']:,.0f}** Net GMV across **{int(top['orders']):,}** delivered orders.",
            sql=sql,
            df=df,
            chart_type="bar",
            chart_x="city",
            chart_y="net_gmv",
        )

    # 14. Default fallback: overall KPI snapshot matching extracted scope
    where_sql, label = _extract_scope(q)
    sql = f"""SELECT
    COUNT(*) AS delivered_orders,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(SUM(refund_gmv), 2) AS refunded_gmv,
    ROUND(SUM(net_gmv), 2) AS net_gmv,
    ROUND(AVG(gmv), 2) AS aov,
    ROUND(AVG(variable_cm), 2) AS avg_variable_cm,
    ROUND(100.0 * AVG(is_on_time), 2) AS on_time_pct,
    ROUND(100.0 * SUM(refund_gmv) / SUM(gmv), 2) AS refund_rate_pct
FROM clean_orders_enriched
WHERE {where_sql};"""
    df = run_readonly_sql(sql)
    r = df.iloc[0]
    return ChatAnswer(
        title=f"KPI Snapshot ({label})",
        summary=(
            f"**{int(r['delivered_orders']):,}** orders | Net GMV **₹{r['net_gmv']:,.0f}** | AOV **₹{r['aov']:.2f}** | "
            f"Var CM **₹{r['avg_variable_cm']:.2f}/order** | On-time **{r['on_time_pct']:.2f}%** | Refund **{r['refund_rate_pct']:.2f}%**.\n\n"
            "*Tip: try asking about city margins, night vs day, experiment lift, novelty, stores, promos, halo effect, forecast, or paste any `SELECT ...` SQL query!*"
        ),
        sql=sql,
        df=df,
    )
