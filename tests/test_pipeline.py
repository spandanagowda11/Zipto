"""Automated verification suite for the Zippto Night Owl analytics pipeline."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from nl_to_sql import answer_question, run_readonly_sql  # noqa: E402

PROC = ROOT / "data" / "processed"
DB_PATH = PROC / "zippto.db"


@pytest.fixture(scope="module")
def con():
    c = sqlite3.connect(str(DB_PATH))
    yield c
    c.close()


@pytest.fixture(scope="module")
def orders():
    return pd.read_parquet(PROC / "orders_clean.parquet")


@pytest.fixture(scope="module")
def store_nights():
    return pd.read_parquet(PROC / "store_nights.parquet")


@pytest.fixture(scope="module")
def users():
    return pd.read_parquet(PROC / "user_level_panel.parquet")


def test_raw_to_clean_row_conservation(con):
    raw_n = con.execute("SELECT COUNT(*) FROM raw_orders").fetchone()[0]
    dedup_n = con.execute("SELECT COUNT(*) FROM stg_orders_dedup").fetchone()[0]
    test_dedup_n = con.execute("SELECT COUNT(*) FROM stg_orders_dedup WHERE is_test = 1").fetchone()[0]
    ref_n = con.execute("SELECT COUNT(*) FROM clean_refunds").fetchone()[0]
    canc_n = con.execute("SELECT COUNT(*) FROM clean_cancelled_orders").fetchone()[0]
    deliv_n = con.execute("SELECT COUNT(*) FROM clean_orders_enriched").fetchone()[0]

    assert raw_n == 340249
    assert raw_n - dedup_n == 3702
    assert dedup_n - test_dedup_n == ref_n + canc_n + deliv_n
    assert deliv_n == 316981


def test_zero_residual_data_quality_issues(con, orders):
    assert orders["order_id"].nunique() == len(orders)
    assert set(orders["city"].unique()) == {"Bengaluru", "Mumbai", "Gurugram", "Hyderabad"}
    assert (orders["discount"] > orders["gmv"]).sum() == 0
    assert (orders["gmv"] <= 0).sum() == 0
    assert orders["delivered_minutes"].isna().sum() == 0
    # Zero store-city mismatches
    mism = con.execute(
        "SELECT COUNT(*) FROM clean_orders_enriched o JOIN raw_stores s ON o.store_id = s.store_id WHERE o.city != s.city"
    ).fetchone()[0]
    assert mism == 0
    # Zero orphan customers
    orph = con.execute(
        "SELECT COUNT(*) FROM clean_orders_enriched o LEFT JOIN raw_customers c ON o.customer_id = c.customer_id WHERE c.customer_id IS NULL"
    ).fetchone()[0]
    assert orph == 0
    # Zero night orders on non-night-enabled stores
    assert ((orders["is_night"] == 1) & (orders["night_enabled"] == 0)).sum() == 0
    # 100% UTC promised-minutes alignment post-launch
    post_utc = orders[(orders["is_post_launch"] == 1) & (orders["is_utc_raw"] == 1)]
    assert ((post_utc["is_night"] == 1) == (post_utc["promised_minutes"] == 15)).all()


def test_store_nights_scaffold_and_margin_identity(orders, store_nights):
    assert len(store_nights) == 16 * 56 == 896
    assert np.isclose(store_nights["fixed_night_store_cost"].sum(), 896 * 2300.0)
    post_night = orders[(orders["is_post_launch"] == 1) & (orders["is_night"] == 1)]
    # Order-level CM sum == variable CM sum - total fixed night store cost
    lhs = post_night["contribution_margin"].sum()
    rhs = post_night["variable_cm"].sum() - store_nights["fixed_night_store_cost"].sum()
    assert np.isclose(lhs, rhs, rtol=1e-6, atol=1e-2)
    # Delivery fee integrity in experiment
    assert set(post_night.loc[post_night["experiment_group"] == "control", "delivery_fee"].unique()) == {25.0}
    assert set(post_night.loc[post_night["experiment_group"] == "free_delivery", "delivery_fee"].unique()) == {0.0}


def test_sql_matches_pandas_all_key_metrics(orders, store_nights, users):
    results = json.loads((PROC / "results_summary.json").read_text(encoding="utf-8"))
    qr = results["questions_raw"]
    post = orders[orders["is_post_launch"] == 1]
    post_night = post[post["is_night"] == 1]
    post_day = post[post["is_night"] == 0]

    # Q1
    assert qr["Q1"][0]["delivered_orders_all_16w"] == len(orders)
    # Q2 total net GMV
    assert np.isclose(sum(r["net_gmv"] for r in qr["Q2"]), post["net_gmv"].sum(), atol=0.1)
    # Q3 share
    assert np.isclose(qr["Q3"][0]["night_order_share_pct"], 100.0 * len(post_night) / len(post), atol=1e-3)
    # Q4 AOV
    q4 = {r["day_night"]: r["aov_gmv"] for r in qr["Q4"]}
    assert np.isclose(q4["Night"], post_night["gmv"].mean(), atol=0.02)
    assert np.isclose(q4["Day"], post_day["gmv"].mean(), atol=0.02)
    # Q5 on-time
    q5 = {r["day_night"]: r["on_time_pct"] for r in qr["Q5"]}
    assert np.isclose(q5["Night"], 100.0 * post_night["is_on_time"].mean(), atol=1e-2)
    assert np.isclose(q5["Day"], 100.0 * post_day["is_on_time"].mean(), atol=1e-2)
    # Q6 contribution margin
    q6 = {r["day_night"]: r["contribution_margin_per_order"] for r in qr["Q6"]}
    night_cm_pd = (post_night["variable_cm"].sum() - store_nights["fixed_night_store_cost"].sum()) / len(post_night)
    assert np.isclose(q6["Night"], night_cm_pd, atol=0.02)
    assert np.isclose(q6["Day"], post_day["variable_cm"].mean(), atol=0.02)
    # Q8 repeat rate
    cnts = post_night.groupby("customer_id").size()
    assert np.isclose(qr["Q8"][0]["night_repeat_rate_pct"], 100.0 * (cnts >= 2).mean(), atol=1e-2)
    # Q9 refund rate
    q9 = {r["day_night"]: r["refund_rate_pct"] for r in qr["Q9"]}
    assert np.isclose(q9["Night"], 100.0 * post_night["refund_gmv"].sum() / post_night["gmv"].sum(), atol=1e-2)
    assert np.isclose(q9["Day"], 100.0 * post_day["refund_gmv"].sum() / post_day["gmv"].sum(), atol=1e-2)
    # Q12 experiment
    assert len(users) == 42000
    trt_u = users[users["experiment_group"] == "free_delivery"]["post_night_orders"].mean()
    ctrl_u = users[users["experiment_group"] == "control"]["post_night_orders"].mean()
    q12 = {r["experiment_group"]: r["night_orders_per_user"] for r in qr["Q12"]}
    assert np.isclose(q12["free_delivery"], trt_u, atol=1e-5)
    assert np.isclose(q12["control"], ctrl_u, atol=1e-5)


def test_nl_to_sql_and_readonly_guards():
    for prompt in [
        "Which city has the worst night contribution margin per order?",
        "What is the free delivery experiment lift?",
        "Show weekly night orders trend for free delivery vs control",
        "How many duplicate rows and UTC rows were fixed?",
        "What is the 4-week night demand forecast?",
    ]:
        ans = answer_question(prompt)
        assert not ans.df.empty, f"Empty result for: {prompt}"

    with pytest.raises(ValueError):
        run_readonly_sql("DROP TABLE clean_orders_enriched;")
    with pytest.raises(ValueError):
        run_readonly_sql("DELETE FROM raw_orders;")
