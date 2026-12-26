"""Comprehensive statistical, financial, experiment, halo, and forecast analysis
for Zippto Night Owl v1.1.

Reads strictly from data/processed/zippto.db and Parquet snapshots built solely
from data/raw/. Outputs structured CSVs + JSON summary consumed by reports,
notebook, charts, tests, and the Streamlit dashboard.
"""
from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import optimize, stats

ROOT = Path(__file__).resolve().parents[1]
PROC_DIR = ROOT / "data" / "processed"
SQL_DIR = ROOT / "sql"
DB_PATH = PROC_DIR / "zippto.db"


def parse_named_queries(sql_path: Path) -> dict[str, tuple[str, str]]:
    """Extracts -- [Q1] Question text ... SQL statement from 03_business_questions.sql."""
    text = sql_path.read_text(encoding="utf-8")
    pattern = re.compile(r"-- \[(Q\d+)\] (.+?)\n(.*?);", re.DOTALL)
    out = {}
    for m in pattern.finditer(text):
        qid, question, query = m.group(1), m.group(2).strip(), m.group(3).strip() + ";"
        out[qid] = (question, query)
    return out


def welch_ci(x: np.ndarray, y: np.ndarray, alpha: float = 0.05) -> dict:
    """Two-sample Welch t-test for mean(x) - mean(y) (x = treatment, y = control)."""
    n1, n2 = len(x), len(y)
    m1, m2 = float(np.mean(x)), float(np.mean(y))
    v1, v2 = float(np.var(x, ddof=1)), float(np.var(y, ddof=1))
    diff = m1 - m2
    se = float(np.sqrt(v1 / n1 + v2 / n2))
    if se == 0:
        return {"t_mean": m1, "c_mean": m2, "diff": diff, "se": 0.0, "ci_lo": diff, "ci_hi": diff, "t_stat": 0.0, "p_value": 1.0, "lift_pct": 0.0}
    df = (v1 / n1 + v2 / n2) ** 2 / ((v1 / n1) ** 2 / (n1 - 1) + (v2 / n2) ** 2 / (n2 - 1))
    t_crit = float(stats.t.ppf(1 - alpha / 2, df))
    t_stat = diff / se
    p_val = float(2 * stats.t.sf(abs(t_stat), df))
    lift_pct = (100.0 * diff / m2) if m2 != 0 else float("nan")
    return {
        "t_mean": m1,
        "c_mean": m2,
        "diff": diff,
        "se": se,
        "ci_lo": diff - t_crit * se,
        "ci_hi": diff + t_crit * se,
        "ci_lo_pct": (100.0 * (diff - t_crit * se) / m2) if m2 != 0 else float("nan"),
        "ci_hi_pct": (100.0 * (diff + t_crit * se) / m2) if m2 != 0 else float("nan"),
        "t_stat": t_stat,
        "p_value": p_val,
        "lift_pct": lift_pct,
    }


def prop_z_ci(k1: int, n1: int, k2: int, n2: int, alpha: float = 0.05) -> dict:
    """Two-proportion z-test (unpooled SE for CI, pooled SE for p-value)."""
    p1, p2 = k1 / n1, k2 / n2
    diff = p1 - p2
    se_unpooled = float(np.sqrt(p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2))
    p_pool = (k1 + k2) / (n1 + n2)
    se_pooled = float(np.sqrt(p_pool * (1 - p_pool) * (1 / n1 + 1 / n2)))
    z = diff / se_pooled if se_pooled > 0 else 0.0
    p_val = float(2 * stats.norm.sf(abs(z)))
    z_crit = float(stats.norm.ppf(1 - alpha / 2))
    lift_pct = (100.0 * diff / p2) if p2 > 0 else float("nan")
    return {
        "t_mean": p1,
        "c_mean": p2,
        "diff": diff,
        "se": se_unpooled,
        "ci_lo": diff - z_crit * se_unpooled,
        "ci_hi": diff + z_crit * se_unpooled,
        "ci_lo_pct": (100.0 * (diff - z_crit * se_unpooled) / p2) if p2 > 0 else float("nan"),
        "ci_hi_pct": (100.0 * (diff + z_crit * se_unpooled) / p2) if p2 > 0 else float("nan"),
        "z_stat": z,
        "p_value": p_val,
        "lift_pct": lift_pct,
    }


def bootstrap_diff_ci(x: np.ndarray, y: np.ndarray, n_boot: int = 2000, seed: int = 42) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    n1, n2 = len(x), len(y)
    diffs = np.empty(n_boot, dtype=np.float64)
    for i in range(n_boot):
        s1 = rng.choice(x, size=n1, replace=True).mean()
        s2 = rng.choice(y, size=n2, replace=True).mean()
        diffs[i] = s1 - s2
    return float(np.percentile(diffs, 2.5)), float(np.percentile(diffs, 97.5))


def ols_fit(y: np.ndarray, X: np.ndarray, names: list[str], hc3: bool = False) -> dict:
    """Exact OLS (optional HC3 robust SEs) using pure NumPy/SciPy."""
    y = np.asarray(y, dtype=np.float64)
    X = np.asarray(X, dtype=np.float64)
    n, k = X.shape
    xtx_inv = np.linalg.inv(X.T @ X)
    beta = xtx_inv @ (X.T @ y)
    resid = y - X @ beta
    df_resid = n - k
    if hc3:
        h = np.einsum("ij,jk,ik->i", X, xtx_inv, X)
        scale = (resid / np.maximum(1.0 - h, 1e-8)) ** 2
        cov = xtx_inv @ (X.T * scale) @ X @ xtx_inv
    else:
        s2 = float((resid @ resid) / df_resid)
        cov = s2 * xtx_inv
    se = np.sqrt(np.maximum(np.diag(cov), 0.0))
    t_stat = beta / np.where(se > 0, se, np.nan)
    p_val = 2.0 * stats.t.sf(np.abs(t_stat), df_resid)
    t_crit = float(stats.t.ppf(0.975, df_resid))
    t_crit80 = float(stats.t.ppf(0.90, df_resid))
    s2_ols = float((resid @ resid) / df_resid)
    return {
        "names": names,
        "beta": beta,
        "se": se,
        "cov": cov,
        "t_stat": t_stat,
        "p_val": p_val,
        "df_resid": df_resid,
        "s2_ols": s2_ols,
        "t_crit95": t_crit,
        "t_crit80": t_crit80,
        "params": {nm: float(beta[i]) for i, nm in enumerate(names)},
        "bse": {nm: float(se[i]) for i, nm in enumerate(names)},
        "pvalues": {nm: float(p_val[i]) for i, nm in enumerate(names)},
        "tvalues": {nm: float(t_stat[i]) for i, nm in enumerate(names)},
        "ci95": {nm: [float(beta[i] - t_crit * se[i]), float(beta[i] + t_crit * se[i])] for i, nm in enumerate(names)},
    }


def ols_predict_intervals(fit: dict, X_new: np.ndarray) -> dict[str, np.ndarray]:
    """Exact OLS point predictions plus 80% and 95% prediction intervals."""
    X_new = np.asarray(X_new, dtype=np.float64)
    mean = X_new @ fit["beta"]
    var_mean = np.einsum("ij,jk,ik->i", X_new, fit["cov"], X_new)
    se_pred = np.sqrt(fit["s2_ols"] + np.maximum(var_mean, 0.0))
    return {
        "mean": mean,
        "lo95": mean - fit["t_crit95"] * se_pred,
        "hi95": mean + fit["t_crit95"] * se_pred,
        "lo80": mean - fit["t_crit80"] * se_pred,
        "hi80": mean + fit["t_crit80"] * se_pred,
    }


def holt_winters_add(y: np.ndarray, horizon: int, m: int = 7) -> tuple[np.ndarray, np.ndarray, dict]:
    """Additive trend + additive seasonal Holt-Winters via L-BFGS-B minimizing SSE."""
    y = np.asarray(y, dtype=np.float64)
    n = len(y)
    # Standard initializations using first 2 full seasons
    l0 = float(np.mean(y[:m]))
    b0 = float((np.mean(y[m : 2 * m]) - np.mean(y[:m])) / m)
    s0 = y[:m] - l0

    def simulate(params):
        alpha, beta, gamma = params
        level, trend = l0, b0
        season = s0.copy()
        fitted = np.empty(n, dtype=np.float64)
        for t in range(n):
            idx = t % m
            fitted[t] = level + trend + season[idx]
            err = y[t] - fitted[t]
            prev_level = level
            level = level + trend + alpha * err
            trend = trend + beta * (level - prev_level - trend)
            season[idx] = season[idx] + gamma * err
        return fitted, level, trend, season

    def loss(params):
        fitted, _, _, _ = simulate(params)
        return float(np.sum((y - fitted) ** 2))

    res = optimize.minimize(loss, x0=[0.25, 0.02, 0.25], bounds=[(0.01, 0.99), (0.001, 0.50), (0.01, 0.99)], method="L-BFGS-B")
    fitted, level, trend, season = simulate(res.x)
    resid = y - fitted
    fc = np.array([level + (h + 1) * trend + season[(n + h) % m] for h in range(horizon)], dtype=np.float64)
    return fc, resid, {"alpha": round(float(res.x[0]), 4), "beta": round(float(res.x[1]), 4), "gamma": round(float(res.x[2]), 4)}


def main() -> None:
    con = sqlite3.connect(str(DB_PATH))
    orders = pd.read_parquet(PROC_DIR / "orders_clean.parquet")
    store_nights = pd.read_parquet(PROC_DIR / "store_nights.parquet")
    users = pd.read_parquet(PROC_DIR / "user_level_panel.parquet")
    cost_sheet = pd.read_sql_query("SELECT * FROM raw_cost_sheet", con).iloc[0].to_dict()

    results: dict = {"cost_sheet": cost_sheet}

    # -------------------------------------------------------------------------
    # 1. Execute all 12 mandatory SQL queries (M3)
    # -------------------------------------------------------------------------
    named_qs = parse_named_queries(SQL_DIR / "03_business_questions.sql")
    q_rows = []
    q_raw = {}
    for qid in [f"Q{i}" for i in range(1, 13)]:
        question, query = named_qs[qid]
        df_q = pd.read_sql_query(query, con)
        q_raw[qid] = df_q.to_dict(orient="records")
        # Concise human-readable answer string
        if qid == "Q1":
            ans = f"{int(df_q.iloc[0]['delivered_orders_all_16w']):,} delivered orders"
        elif qid == "Q2":
            ans = " | ".join(
                f"#{int(r['rank'])} {r['city']}: ₹{r['net_gmv']:,.2f}"
                for _, r in df_q.iterrows()
            )
        elif qid == "Q3":
            r = df_q.iloc[0]
            ans = f"{r['night_order_share_pct']:.2f}% ({int(r['night_orders']):,} / {int(r['total_orders']):,})"
        elif qid == "Q4":
            ans = " | ".join(f"{r['day_night']}: ₹{r['aov_gmv']:,.2f}" for _, r in df_q.iterrows())
        elif qid == "Q5":
            ans = " | ".join(f"{r['day_night']}: {r['on_time_pct']:.2f}%" for _, r in df_q.iterrows())
        elif qid == "Q6":
            ans = " | ".join(
                f"{r['day_night']}: ₹{r['contribution_margin_per_order']:,.2f}/order"
                for _, r in df_q.iterrows()
            )
        elif qid == "Q7":
            worst = df_q.iloc[0]
            ans = f"{worst['city']} (₹{worst['contribution_margin_per_night_order']:,.2f}/night order)"
        elif qid == "Q8":
            r = df_q.iloc[0]
            ans = f"{r['night_repeat_rate_pct']:.2f}% ({int(r['repeat_night_customers']):,} / {int(r['night_customers']):,})"
        elif qid == "Q9":
            ans = " | ".join(f"{r['day_night']}: {r['refund_rate_pct']:.2f}%" for _, r in df_q.iterrows())
        elif qid == "Q10":
            r = df_q.iloc[0]
            ans = f"{int(r['duplicate_rows_removed']):,} duplicate rows removed ({int(r['raw_rows']):,} -> {int(r['dedup_rows']):,})"
        elif qid == "Q11":
            r = df_q.iloc[0]
            ans = f"{int(r['raw_utc_rows']):,} raw UTC rows (legacy_pos; {int(r['flipped_day_night_rows']):,} flip Day/Night)"
        elif qid == "Q12":
            ctrl = df_q[df_q["experiment_group"] == "control"].iloc[0]
            trt = df_q[df_q["experiment_group"] == "free_delivery"].iloc[0]
            ans = (
                f"Free delivery: {trt['night_orders_per_user']:.4f} | "
                f"Control: {ctrl['night_orders_per_user']:.4f} | "
                f"Lift: +{trt['lift_pct_free_vs_control']:.2f}%"
            )
        else:
            ans = str(df_q.to_dict(orient="records"))
        q_rows.append({"qid": qid, "question": question, "answer": ans, "sql_query": query})

    q_df = pd.DataFrame(q_rows)
    q_df.to_csv(PROC_DIR / "q1_to_q12_answers.csv", index=False)
    results["questions_raw"] = q_raw
    results["questions_table"] = q_rows

    # -------------------------------------------------------------------------
    # 2. Unit Economics (M2) + Break-Even Analysis
    # -------------------------------------------------------------------------
    ue_hb = pd.read_sql_query("SELECT * FROM vw_unit_economics_hour_band", con)
    ue_city = pd.read_sql_query("SELECT * FROM vw_unit_economics_city", con)

    # Hourly breakdown (0..23 IST since launch)
    post = orders[orders["is_post_launch"] == 1].copy()
    post_night = post[post["is_night"] == 1].copy()
    post_day = post[post["is_night"] == 0].copy()

    ue_hourly = (
        post.groupby(["hour_ist", "day_night", "hour_band"], as_index=False)
        .agg(
            orders=("order_id", "count"),
            gmv=("gmv", "sum"),
            aov=("gmv", "mean"),
            avg_discount=("discount", "mean"),
            avg_goods_gm=("goods_gross_margin", "mean"),
            avg_delivery_fee=("delivery_fee", "mean"),
            avg_net_revenue=("net_revenue", "mean"),
            avg_rider_cost=("rider_cost", "mean"),
            avg_packaging_cost=("packaging_cost", "mean"),
            avg_night_store_cost=("night_store_cost_alloc", "mean"),
            avg_variable_cm=("variable_cm", "mean"),
            avg_contribution_margin=("contribution_margin", "mean"),
            total_cm=("contribution_margin", "sum"),
            on_time_pct=("is_on_time", lambda s: 100.0 * s.mean()),
            refund_rate_pct=("refund_gmv", lambda s: 0.0),
        )
    )
    # Fix exact refund rate per hour
    ref_hr = post.groupby("hour_ist").apply(lambda d: 100.0 * d["refund_gmv"].sum() / d["gmv"].sum(), include_groups=False)
    ue_hourly["refund_rate_pct"] = ue_hourly["hour_ist"].map(ref_hr).round(2)
    ue_hourly.to_csv(PROC_DIR / "unit_economics_hourly.csv", index=False)

    # Store-level night economics
    sn_store = store_nights.groupby(["store_id", "city"], as_index=False).agg(
        nights=("night_date", "count"),
        fixed_night_cost=("fixed_night_store_cost", "sum"),
        zero_order_nights=("is_zero_order_store_night", "sum"),
    )
    ord_store = (
        post_night.groupby(["store_id", "city"], as_index=False)
        .agg(
            night_orders=("order_id", "count"),
            gmv=("gmv", "sum"),
            aov=("gmv", "mean"),
            avg_delivery_fee=("delivery_fee", "mean"),
            avg_net_revenue=("net_revenue", "mean"),
            avg_variable_cm=("variable_cm", "mean"),
            total_variable_cm=("variable_cm", "sum"),
            on_time_pct=("is_on_time", lambda s: 100.0 * s.mean()),
            refund_gmv=("refund_gmv", "sum"),
        )
    )
    ue_store = sn_store.merge(ord_store, on=["store_id", "city"], how="left")
    ue_store["night_orders"] = ue_store["night_orders"].fillna(0).astype(int)
    ue_store["total_variable_cm"] = ue_store["total_variable_cm"].fillna(0.0)
    ue_store["orders_per_store_night"] = ue_store["night_orders"] / ue_store["nights"]
    ue_store["avg_store_cost_per_order"] = ue_store["fixed_night_cost"] / ue_store["night_orders"].replace(0, np.nan)
    ue_store["total_cm"] = ue_store["total_variable_cm"] - ue_store["fixed_night_cost"]
    ue_store["avg_cm_per_order"] = ue_store["total_cm"] / ue_store["night_orders"].replace(0, np.nan)
    ue_store["refund_rate_pct"] = 100.0 * ue_store["refund_gmv"] / ue_store["gmv"].replace(0, np.nan)
    # Break-even orders per store-night at current variable CM/order
    ue_store["breakeven_orders_per_night"] = np.where(
        ue_store["avg_variable_cm"] > 0,
        2300.0 / ue_store["avg_variable_cm"],
        np.nan,
    )
    ue_store = ue_store.sort_values("avg_cm_per_order")
    ue_store.to_csv(PROC_DIR / "unit_economics_store.csv", index=False)

    # Night unit economics by city x experiment_group
    city_exp_night = (
        post_night.groupby(["city", "experiment_group"], as_index=False)
        .agg(
            night_orders=("order_id", "count"),
            aov=("gmv", "mean"),
            avg_discount=("discount", "mean"),
            avg_goods_gm=("goods_gross_margin", "mean"),
            avg_delivery_fee=("delivery_fee", "mean"),
            avg_net_revenue=("net_revenue", "mean"),
            avg_rider_cost=("rider_cost", "mean"),
            avg_packaging_cost=("packaging_cost", "mean"),
            avg_variable_cm=("variable_cm", "mean"),
            avg_cm_alloc=("contribution_margin", "mean"),
            total_variable_cm=("variable_cm", "sum"),
            total_cm_alloc=("contribution_margin", "sum"),
            on_time_pct=("is_on_time", lambda s: 100.0 * s.mean()),
        )
    )
    city_exp_night.to_csv(PROC_DIR / "unit_economics_city_exp_night.csv", index=False)

    # Night vs Day exact overall metrics + break-even levers
    vcm_night_all = float(post_night["variable_cm"].mean())
    vcm_night_ctrl = float(post_night[post_night["experiment_group"] == "control"]["variable_cm"].mean())
    vcm_night_free = float(post_night[post_night["experiment_group"] == "free_delivery"]["variable_cm"].mean())
    total_fixed_night = float(store_nights["fixed_night_store_cost"].sum())
    orders_per_sn = float(len(post_night) / len(store_nights))

    breakeven = {
        "total_fixed_night_cost": total_fixed_night,
        "total_store_nights": int(len(store_nights)),
        "zero_order_store_nights": int(store_nights["is_zero_order_store_night"].sum()),
        "avg_orders_per_store_night": round(orders_per_sn, 2),
        "vcm_per_night_order_all": round(vcm_night_all, 2),
        "vcm_per_night_order_control": round(vcm_night_ctrl, 2),
        "vcm_per_night_order_free_delivery": round(vcm_night_free, 2),
        "breakeven_orders_per_sn_current_mix": round(2300.0 / vcm_night_all, 1) if vcm_night_all > 0 else None,
        "breakeven_orders_per_sn_at_25_fee": round(2300.0 / vcm_night_ctrl, 1) if vcm_night_ctrl > 0 else None,
        "breakeven_orders_per_sn_at_0_fee": round(2300.0 / vcm_night_free, 1) if vcm_night_free > 0 else None,
        "min_aov_for_breakeven_current_fee_and_vol": None,
        "extra_delivery_fee_needed_for_breakeven_all": round(-float(post_night["contribution_margin"].mean()), 2),
        "refund_sensitivity_night_cm_base": round(float(post_night["contribution_margin"].mean()), 2),
        "refund_sensitivity_night_cm_22pct_clawback": round(float(post_night["cm_refund_margin_adj"].mean()), 2),
        "refund_sensitivity_night_cm_100pct_loss": round(float(post_night["cm_full_refund_loss"].mean()), 2),
        "refund_sensitivity_day_cm_base": round(float(post_day["contribution_margin"].mean()), 2),
        "refund_sensitivity_day_cm_22pct_clawback": round(float(post_day["cm_refund_margin_adj"].mean()), 2),
        "refund_sensitivity_day_cm_100pct_loss": round(float(post_day["cm_full_refund_loss"].mean()), 2),
        "night_store_cost_min_per_order": round(float(store_nights["store_cost_per_order"].min()), 2),
        "night_store_cost_max_per_order": round(float(store_nights["store_cost_per_order"].max()), 2),
        "night_store_cost_avg_per_order": round(total_fixed_night / len(post_night), 2),
    }
    # Min GMV needed at current discount rate (~avg disc/gmv), current fee, current volume (32.75 orders/sn)
    disc_rate_n = float(post_night["discount"].sum() / post_night["gmv"].sum())
    needed_goods_gm = 58.0 + 7.0 + (2300.0 / orders_per_sn) - float(post_night["delivery_fee"].mean())
    breakeven["min_aov_for_breakeven_current_fee_and_vol"] = round(needed_goods_gm / (0.22 * (1.0 - disc_rate_n)), 2)

    # Also compute exact margin-positive scenario: what fee at ₹35/₹40 + target AOV/stores?
    ue_hb.to_csv(PROC_DIR / "unit_economics_hour_band.csv", index=False)
    ue_city.to_csv(PROC_DIR / "unit_economics_city.csv", index=False)
    results["unit_economics_city"] = ue_city.to_dict(orient="records")
    results["unit_economics_hour_band"] = ue_hb.to_dict(orient="records")
    results["breakeven"] = breakeven

    # -------------------------------------------------------------------------
    # 3. Experiment Readout (M4)
    # -------------------------------------------------------------------------
    trt = users[users["experiment_group"] == "free_delivery"].copy()
    ctrl = users[users["experiment_group"] == "control"].copy()
    n_trt, n_ctrl = len(trt), len(ctrl)

    # SRM chi-square test against 50/50 split
    srm_stat, srm_p = stats.chisquare([n_trt, n_ctrl], [len(users) / 2, len(users) / 2])

    # Pre-launch balance checks (W1-W8)
    bal_orders = welch_ci(trt["pre_day_orders"].to_numpy(), ctrl["pre_day_orders"].to_numpy())
    bal_gmv = welch_ci(trt["pre_day_gmv"].to_numpy(), ctrl["pre_day_gmv"].to_numpy())
    bal_vcm = welch_ci(trt["pre_day_vcm"].to_numpy(), ctrl["pre_day_vcm"].to_numpy())
    bal_tenure = welch_ci(trt["tenure_days_at_launch"].to_numpy(), ctrl["tenure_days_at_launch"].to_numpy())
    city_ct = pd.crosstab(users["city"], users["experiment_group"])
    city_chi2, city_p, _, _ = stats.chi2_contingency(city_ct)

    balance = {
        "n_free_delivery": n_trt,
        "n_control": n_ctrl,
        "share_free_delivery_pct": round(100.0 * n_trt / len(users), 3),
        "srm_chi2": round(float(srm_stat), 4),
        "srm_p_value": round(float(srm_p), 4),
        "srm_pass_005": bool(srm_p >= 0.05),
        "srm_pass_001": bool(srm_p >= 0.01),
        "pre_day_orders_per_user": bal_orders,
        "pre_day_gmv_per_user": bal_gmv,
        "pre_day_vcm_per_user": bal_vcm,
        "tenure_days": bal_tenure,
        "city_chi2": round(float(city_chi2), 4),
        "city_p_value": round(float(city_p), 4),
        "city_distribution": city_ct.reset_index().to_dict(orient="records"),
    }

    # Primary & secondary experiment metrics (unit = assigned user for causal metrics!)
    # Note: AOV, repeat|converted, refund rate, and VCM|order are CONDITIONAL metrics (flagged!)
    conv = prop_z_ci(int(trt["converted_night"].sum()), n_trt, int(ctrl["converted_night"].sum()), n_ctrl)
    freq = welch_ci(trt["post_night_orders"].to_numpy(), ctrl["post_night_orders"].to_numpy())
    rep_uncond = prop_z_ci(int(trt["repeat_night"].sum()), n_trt, int(ctrl["repeat_night"].sum()), n_ctrl)

    trt_conv = trt[trt["converted_night"] == 1]
    ctrl_conv = ctrl[ctrl["converted_night"] == 1]
    rep_cond = prop_z_ci(int(trt_conv["repeat_night"].sum()), len(trt_conv), int(ctrl_conv["repeat_night"].sum()), len(ctrl_conv))

    n_ord_trt = post_night[post_night["experiment_group"] == "free_delivery"]
    n_ord_ctrl = post_night[post_night["experiment_group"] == "control"]
    aov_night = welch_ci(n_ord_trt["gmv"].to_numpy(), n_ord_ctrl["gmv"].to_numpy())
    refund_ord_rate = prop_z_ci(int(n_ord_trt["is_refunded"].sum()), len(n_ord_trt), int(n_ord_ctrl["is_refunded"].sum()), len(n_ord_ctrl))
    vcm_per_order = welch_ci(n_ord_trt["variable_cm"].to_numpy(), n_ord_ctrl["variable_cm"].to_numpy())
    cm_alloc_per_order = welch_ci(n_ord_trt["contribution_margin"].to_numpy(), n_ord_ctrl["contribution_margin"].to_numpy())

    gmv_per_user = welch_ci(trt["post_night_gmv"].to_numpy(), ctrl["post_night_gmv"].to_numpy())
    vcm_per_user = welch_ci(trt["post_night_vcm"].to_numpy(), ctrl["post_night_vcm"].to_numpy())
    boot_vcm_lo, boot_vcm_hi = bootstrap_diff_ci(trt["post_night_vcm"].to_numpy(), ctrl["post_night_vcm"].to_numpy(), n_boot=1500)
    cm_alloc_per_user = welch_ci(trt["post_night_cm"].to_numpy(), ctrl["post_night_cm"].to_numpy())
    fee_per_user = welch_ci(trt["post_night_fee"].to_numpy(), ctrl["post_night_fee"].to_numpy())

    # Daytime spillover & Total (Day + Night) causal check
    post_day_ord_u = welch_ci(trt["post_day_orders"].to_numpy(), ctrl["post_day_orders"].to_numpy())
    post_day_vcm_u = welch_ci(trt["post_day_vcm"].to_numpy(), ctrl["post_day_vcm"].to_numpy())
    delta_day_ord_u = welch_ci(
        (trt["post_day_orders"] - trt["pre_day_orders"]).to_numpy(),
        (ctrl["post_day_orders"] - ctrl["pre_day_orders"]).to_numpy(),
    )
    delta_day_vcm_u = welch_ci(
        (trt["post_day_vcm"] - trt["pre_day_vcm"]).to_numpy(),
        (ctrl["post_day_vcm"] - ctrl["pre_day_vcm"]).to_numpy(),
    )
    total_ord_u = welch_ci(trt["post_total_orders"].to_numpy(), ctrl["post_total_orders"].to_numpy())
    total_vcm_u = welch_ci(trt["post_total_vcm"].to_numpy(), ctrl["post_total_vcm"].to_numpy())

    # CUPED adjustment on night orders per user using pre_day_orders
    y_all = users["post_night_orders"].to_numpy(dtype=float)
    x_all = users["pre_day_orders"].to_numpy(dtype=float)
    theta = float(np.cov(y_all, x_all, ddof=1)[0, 1] / np.var(x_all, ddof=1))
    users["cuped_night_orders"] = y_all - theta * (x_all - x_all.mean())
    cuped_freq = welch_ci(
        users.loc[users["experiment_group"] == "free_delivery", "cuped_night_orders"].to_numpy(),
        users.loc[users["experiment_group"] == "control", "cuped_night_orders"].to_numpy(),
    )
    cuped_var_red = 100.0 * (1.0 - np.var(users["cuped_night_orders"], ddof=1) / np.var(y_all, ddof=1))

    exp_rows = [
        ("Night conversion rate (%)", "ITT (all 42,000 users)", conv, 100.0, "pct_pts"),
        ("Night orders / assigned user (Q12)", "ITT (all 42,000 users)", freq, 1.0, "count"),
        ("Night orders / user (CUPED-adjusted)", "ITT + pre_day covariate", cuped_freq, 1.0, "count"),
        ("Night repeat >=2 orders / user (%)", "ITT (all 42,000 users)", rep_uncond, 100.0, "pct_pts"),
        ("Night repeat rate | >=1 order (%)", "Conditional (selection caveat)", rep_cond, 100.0, "pct_pts"),
        ("Night GMV / assigned user (₹)", "ITT (all 42,000 users)", gmv_per_user, 1.0, "inr"),
        ("Night AOV | order placed (₹)", "Conditional (selection caveat)", aov_night, 1.0, "inr"),
        ("Night refunded orders % | order", "Conditional (selection caveat)", refund_ord_rate, 100.0, "pct_pts"),
        ("Night delivery fee / user (₹)", "ITT (fee waiver cost)", fee_per_user, 1.0, "inr"),
        ("Night variable CM / user (₹)", "ITT (excl. fixed store cost)", vcm_per_user, 1.0, "inr"),
        ("Night variable CM / order (₹)", "Conditional (excl. fixed cost)", vcm_per_order, 1.0, "inr"),
        ("Night fully-loaded CM / user (₹)", "ITT (incl. alloc store cost)", cm_alloc_per_user, 1.0, "inr"),
        ("Post-launch Day orders / user", "ITT spillover check", post_day_ord_u, 1.0, "count"),
        ("Delta Day orders/user (Post - Pre)", "ITT DiD spillover check", delta_day_ord_u, 1.0, "count"),
        ("Post-launch Day variable CM / user (₹)", "ITT spillover check", post_day_vcm_u, 1.0, "inr"),
        ("Total orders / user (Day + Night)", "ITT overall net volume", total_ord_u, 1.0, "count"),
        ("Total variable CM / user (Day + Night, ₹)", "ITT overall net profit", total_vcm_u, 1.0, "inr"),
    ]
    exp_readout_list = []
    for name, scope, d, scale, unit in exp_rows:
        exp_readout_list.append({
            "metric": name,
            "scope": scope,
            "unit": unit,
            "free_delivery": round(d["t_mean"] * scale, 4),
            "control": round(d["c_mean"] * scale, 4),
            "abs_diff": round(d["diff"] * scale, 4),
            "ci_95_lo": round(d["ci_lo"] * scale, 4),
            "ci_95_hi": round(d["ci_hi"] * scale, 4),
            "rel_lift_pct": round(d["lift_pct"], 2),
            "p_value": d["p_value"],
            "significant_005": bool(d["p_value"] < 0.05),
        })
    exp_readout_df = pd.DataFrame(exp_readout_list)
    exp_readout_df.to_csv(PROC_DIR / "experiment_readout.csv", index=False)

    # Incremental cost per incremental night order!
    inc_orders_per_user = freq["diff"]
    inc_vcm_per_user = vcm_per_user["diff"]
    fee_waived_total = float(25.0 * len(n_ord_trt))
    inc_orders_total = len(n_ord_trt) - (ctrl["post_night_orders"].mean() * n_trt)
    inc_vcm_total = float(inc_vcm_per_user * n_trt)
    unit_economics_of_test = {
        "fee_waived_total_inr": round(fee_waived_total, 2),
        "incremental_night_orders_est": round(float(inc_orders_total), 1),
        "incremental_night_vcm_per_user_inr": round(float(inc_vcm_per_user), 2),
        "bootstrap_95ci_vcm_per_user": [round(boot_vcm_lo, 2), round(boot_vcm_hi, 2)],
        "incremental_night_vcm_total_inr": round(inc_vcm_total, 2),
        "incremental_vcm_per_incremental_order_inr": round(inc_vcm_total / inc_orders_total, 2) if inc_orders_total else None,
        "total_day_plus_night_vcm_diff_per_user": round(float(total_vcm_u["diff"]), 2),
        "total_day_plus_night_vcm_ci95": [round(float(total_vcm_u["ci_lo"]), 2), round(float(total_vcm_u["ci_hi"]), 2)],
        "total_day_plus_night_vcm_p": float(total_vcm_u["p_value"]),
        "cuped_theta": round(theta, 5),
        "cuped_variance_reduction_pct": round(float(cuped_var_red), 2),
    }

    # Weekly Novelty Effect Check (W9–W16)
    weekly_rows = []
    for wk in range(9, 17):
        wdf = post_night[post_night["week_num"] == wk]
        wt = wdf[wdf["experiment_group"] == "free_delivery"]
        wc = wdf[wdf["experiment_group"] == "control"]
        t_cnts = wt.groupby("customer_id").size().reindex(trt["customer_id"], fill_value=0).to_numpy()
        c_cnts = wc.groupby("customer_id").size().reindex(ctrl["customer_id"], fill_value=0).to_numpy()
        stat_w = welch_ci(t_cnts, c_cnts)
        conv_w = prop_z_ci(int((t_cnts >= 1).sum()), n_trt, int((c_cnts >= 1).sum()), n_ctrl)
        t_vcm = wt.groupby("customer_id")["variable_cm"].sum().reindex(trt["customer_id"], fill_value=0.0).to_numpy()
        c_vcm = wc.groupby("customer_id")["variable_cm"].sum().reindex(ctrl["customer_id"], fill_value=0.0).to_numpy()
        vcm_w = welch_ci(t_vcm, c_vcm)
        wk_start = str(wdf["week_start_date"].min())
        weekly_rows.append({
            "week_num": wk,
            "week_idx": wk - 8,
            "week_start_date": wk_start,
            "trt_orders": int(len(wt)),
            "ctrl_orders": int(len(wc)),
            "trt_orders_per_user": round(stat_w["t_mean"], 5),
            "ctrl_orders_per_user": round(stat_w["c_mean"], 5),
            "abs_diff": round(stat_w["diff"], 5),
            "ci_95_lo": round(stat_w["ci_lo"], 5),
            "ci_95_hi": round(stat_w["ci_hi"], 5),
            "lift_pct": round(stat_w["lift_pct"], 2),
            "lift_ci_lo_pct": round(stat_w["ci_lo_pct"], 2),
            "lift_ci_hi_pct": round(stat_w["ci_hi_pct"], 2),
            "p_value": stat_w["p_value"],
            "trt_conv_pct": round(100.0 * conv_w["t_mean"], 3),
            "ctrl_conv_pct": round(100.0 * conv_w["c_mean"], 3),
            "trt_aov": round(float(wt["gmv"].mean()), 2),
            "ctrl_aov": round(float(wc["gmv"].mean()), 2),
            "trt_vcm_per_user": round(vcm_w["t_mean"], 2),
            "ctrl_vcm_per_user": round(vcm_w["c_mean"], 2),
            "vcm_diff_per_user": round(vcm_w["diff"], 2),
        })
    exp_weekly_df = pd.DataFrame(weekly_rows)
    exp_weekly_df.to_csv(PROC_DIR / "experiment_weekly.csv", index=False)

    # Formal novelty trend test: OLS regression of weekly lift_pct & abs_diff on week_idx
    X_wk = np.column_stack([np.ones(len(exp_weekly_df)), exp_weekly_df["week_idx"].to_numpy(float)])
    ols_lift = ols_fit(exp_weekly_df["lift_pct"].to_numpy(float), X_wk, ["intercept", "week_idx"])
    ols_diff = ols_fit(exp_weekly_df["abs_diff"].to_numpy(float), X_wk, ["intercept", "week_idx"])
    ols_ctrl_growth = ols_fit(exp_weekly_df["ctrl_orders_per_user"].to_numpy(float), X_wk, ["intercept", "week_idx"])
    ols_trt_growth = ols_fit(exp_weekly_df["trt_orders_per_user"].to_numpy(float), X_wk, ["intercept", "week_idx"])
    # Early (W9-W10) vs Late (W15-W16) lift comparison
    novelty_stats = {
        "lift_pct_w9_w10_avg": round(float(exp_weekly_df[exp_weekly_df["week_num"].isin([9, 10])]["lift_pct"].mean()), 2),
        "lift_pct_w15_w16_avg": round(float(exp_weekly_df[exp_weekly_df["week_num"].isin([15, 16])]["lift_pct"].mean()), 2),
        "lift_slope_pct_per_week": round(float(ols_lift["params"]["week_idx"]), 3),
        "lift_slope_p_value": round(float(ols_lift["pvalues"]["week_idx"]), 4),
        "abs_diff_slope_per_week": round(float(ols_diff["params"]["week_idx"]), 5),
        "abs_diff_slope_p_value": round(float(ols_diff["pvalues"]["week_idx"]), 4),
        "ctrl_growth_per_week": round(float(ols_ctrl_growth["params"]["week_idx"]), 5),
        "ctrl_growth_p_value": round(float(ols_ctrl_growth["pvalues"]["week_idx"]), 4),
        "trt_growth_per_week": round(float(ols_trt_growth["params"]["week_idx"]), 5),
        "trt_growth_p_value": round(float(ols_trt_growth["pvalues"]["week_idx"]), 4),
        "interpretation": "",
    }
    if ols_lift["pvalues"]["week_idx"] < 0.05 and ols_lift["params"]["week_idx"] < 0:
        novelty_stats["interpretation"] = "Statistically significant novelty decay: relative lift shrinks over W9-W16."
    elif ols_lift["pvalues"]["week_idx"] < 0.05 and ols_lift["params"]["week_idx"] > 0:
        novelty_stats["interpretation"] = "Lift grows over W9-W16 (habit reinforcement rather than novelty decay)."
    else:
        novelty_stats["interpretation"] = "No statistically significant linear trend in lift % across W9-W16 (effect persists)."

    # City-level experiment heterogeneity
    exp_city_rows = []
    for c in sorted(users["city"].unique()):
        ct = trt[trt["city"] == c]
        cc = ctrl[ctrl["city"] == c]
        fw = welch_ci(ct["post_night_orders"].to_numpy(), cc["post_night_orders"].to_numpy())
        vw = welch_ci(ct["post_night_vcm"].to_numpy(), cc["post_night_vcm"].to_numpy())
        cw = prop_z_ci(int(ct["converted_night"].sum()), len(ct), int(cc["converted_night"].sum()), len(cc))
        exp_city_rows.append({
            "city": c,
            "n_trt": len(ct),
            "n_ctrl": len(cc),
            "trt_orders_per_user": round(fw["t_mean"], 4),
            "ctrl_orders_per_user": round(fw["c_mean"], 4),
            "lift_pct": round(fw["lift_pct"], 2),
            "freq_p_value": fw["p_value"],
            "conv_lift_pct_pts": round(100.0 * cw["diff"], 2),
            "vcm_diff_per_user": round(vw["diff"], 2),
            "vcm_p_value": vw["p_value"],
        })
    exp_city_df = pd.DataFrame(exp_city_rows)
    exp_city_df.to_csv(PROC_DIR / "experiment_city.csv", index=False)

    # Cohort retention: % of W9-W12 night triers ordering again in later weeks
    first_wk = post_night.groupby("customer_id")["week_num"].min()
    cust_wks = post_night.groupby("customer_id")["week_num"].apply(set)
    retention_rows = []
    for cohort_wk in [9, 10, 11, 12]:
        c_ids = first_wk[first_wk == cohort_wk].index
        n_c = len(c_ids)
        row = {"cohort_week": f"W{cohort_wk}", "cohort_size": int(n_c)}
        for offset in range(1, 17 - cohort_wk):
            tgt_wk = cohort_wk + offset
            ret = sum(1 for cid in c_ids if tgt_wk in cust_wks[cid]) / n_c
            row[f"wk_plus_{offset}"] = round(100.0 * ret, 2)
        retention_rows.append(row)
    retention_df = pd.DataFrame(retention_rows)
    retention_df.to_csv(PROC_DIR / "night_cohort_retention.csv", index=False)

    results["experiment"] = {
        "balance": balance,
        "readout": exp_readout_list,
        "unit_economics_of_test": unit_economics_of_test,
        "novelty": novelty_stats,
        "city_heterogeneity": exp_city_rows,
        "cohort_retention": retention_rows,
    }

    # -------------------------------------------------------------------------
    # 4. Bonus 1: Do night users order more during the day too? (Halo vs Selection!)
    # -------------------------------------------------------------------------
    users["is_night_user"] = (users["post_night_orders"] >= 1).astype(int)
    users["is_repeat_night_user"] = (users["post_night_orders"] >= 2).astype(int)
    users["delta_day_orders"] = users["post_day_orders"] - users["pre_day_orders"]
    users["delta_day_gmv"] = users["post_day_gmv"] - users["pre_day_gmv"]
    users["delta_day_vcm"] = users["post_day_vcm"] - users["pre_day_vcm"]
    users["is_free_delivery"] = (users["experiment_group"] == "free_delivery").astype(int)

    nu = users[users["is_night_user"] == 1]
    nnu = users[users["is_night_user"] == 0]

    naive_pre = welch_ci(nu["pre_day_orders"].to_numpy(), nnu["pre_day_orders"].to_numpy())
    naive_post = welch_ci(nu["post_day_orders"].to_numpy(), nnu["post_day_orders"].to_numpy())
    did_obs = welch_ci(nu["delta_day_orders"].to_numpy(), nnu["delta_day_orders"].to_numpy())
    did_gmv = welch_ci(nu["delta_day_gmv"].to_numpy(), nnu["delta_day_gmv"].to_numpy())
    did_vcm = welch_ci(nu["delta_day_vcm"].to_numpy(), nnu["delta_day_vcm"].to_numpy())

    # OLS ANCOVA (HC3 robust SEs) controlling for pre_day_orders + city + tenure
    city_dummies = pd.get_dummies(users["city"], drop_first=True, dtype=float)
    X_anc = np.column_stack([
        np.ones(len(users)),
        users["is_night_user"].to_numpy(float),
        users["pre_day_orders"].to_numpy(float),
        users["tenure_days_at_launch"].to_numpy(float),
        city_dummies.to_numpy(float),
    ])
    anc_names = ["intercept", "is_night_user", "pre_day_orders", "tenure_days"] + list(city_dummies.columns)
    ancova = ols_fit(users["post_day_orders"].to_numpy(float), X_anc, anc_names, hc3=True)

    # Causal ITT test via random assignment (no selection bias!)
    X_itt = np.column_stack([
        np.ones(len(users)),
        users["is_free_delivery"].to_numpy(float),
        users["pre_day_orders"].to_numpy(float),
        city_dummies.to_numpy(float),
    ])
    itt_names = ["intercept", "is_free_delivery", "pre_day_orders"] + list(city_dummies.columns)
    itt_day_ancova = ols_fit(users["post_day_orders"].to_numpy(float), X_itt, itt_names, hc3=True)

    # Dose-response (0 vs 1 vs 2-3 vs 4+ night orders)
    users["night_bucket"] = pd.cut(
        users["post_night_orders"],
        bins=[-1, 0, 1, 3, 1000],
        labels=["0 (Day-only)", "1 night order", "2-3 night orders", "4+ night orders"],
    )
    dose_df = (
        users.groupby("night_bucket", observed=True)
        .agg(
            users=("customer_id", "count"),
            pre_day_orders=("pre_day_orders", "mean"),
            post_day_orders=("post_day_orders", "mean"),
            delta_day_orders=("delta_day_orders", "mean"),
            pre_day_gmv=("pre_day_gmv", "mean"),
            post_day_gmv=("post_day_gmv", "mean"),
            delta_day_gmv=("delta_day_gmv", "mean"),
            post_day_vcm=("post_day_vcm", "mean"),
            delta_day_vcm=("delta_day_vcm", "mean"),
        )
        .reset_index()
    )
    dose_df.to_csv(PROC_DIR / "halo_analysis.csv", index=False)

    # Exact Wald / IV estimator via free_delivery instrument
    wald_num = float(delta_day_ord_u["diff"])
    wald_den = float(freq["diff"])
    wald_iv = wald_num / wald_den if wald_den != 0 else float("nan")
    X_iv = np.column_stack([np.ones(len(users)), users["is_free_delivery"].to_numpy(float)])
    rf = ols_fit(users["delta_day_orders"].to_numpy(float), X_iv, ["intercept", "is_free_delivery"], hc3=True)
    fs = ols_fit(users["post_night_orders"].to_numpy(float), X_iv, ["intercept", "is_free_delivery"], hc3=True)

    halo = {
        "night_users_cnt": int(len(nu)),
        "day_only_users_cnt": int(len(nnu)),
        "naive_pre_day_orders": naive_pre,
        "naive_post_day_orders": naive_post,
        "did_delta_day_orders": did_obs,
        "did_delta_day_gmv": did_gmv,
        "did_delta_day_vcm": did_vcm,
        "ancova_coef_is_night_user": round(ancova["params"]["is_night_user"], 4),
        "ancova_se": round(ancova["bse"]["is_night_user"], 4),
        "ancova_p_value": ancova["pvalues"]["is_night_user"],
        "ancova_ci95": [round(ancova["ci95"]["is_night_user"][0], 4), round(ancova["ci95"]["is_night_user"][1], 4)],
        "itt_day_orders_ancova_coef": round(itt_day_ancova["params"]["is_free_delivery"], 4),
        "itt_day_orders_ancova_se": round(itt_day_ancova["bse"]["is_free_delivery"], 4),
        "itt_day_orders_ancova_p": itt_day_ancova["pvalues"]["is_free_delivery"],
        "itt_day_orders_ancova_ci95": [round(itt_day_ancova["ci95"]["is_free_delivery"][0], 4), round(itt_day_ancova["ci95"]["is_free_delivery"][1], 4)],
        "itt_delta_day_orders_coef": round(rf["params"]["is_free_delivery"], 4),
        "itt_delta_day_orders_p": rf["pvalues"]["is_free_delivery"],
        "wald_iv_day_per_night_order": round(wald_iv, 4),
        "first_stage_night_orders_coef": round(fs["params"]["is_free_delivery"], 4),
        "first_stage_f_stat": round(float(fs["tvalues"]["is_free_delivery"] ** 2), 2),
        "dose_response": dose_df.to_dict(orient="records"),
    }
    results["halo_analysis"] = halo

    # -------------------------------------------------------------------------
    # 5. Bonus 2: 4-Week Night Demand Forecast (28 days: 2026-11-23 .. 2026-12-20)
    # -------------------------------------------------------------------------
    daily = pd.read_sql_query("SELECT * FROM vw_daily_night_demand", con)
    daily["date"] = pd.to_datetime(daily["date"])
    daily = daily.sort_values("date").reset_index(drop=True)
    daily["t"] = np.arange(len(daily))
    daily["dow"] = daily["date"].dt.dayofweek  # 0=Mon..6=Sun

    # Rolling holdout backtest: train = first 42 days (W9-W14), test = last 14 days (W15-W16)
    train = daily.iloc[:42].copy()
    test = daily.iloc[42:].copy()

    # Model 1: Seasonal Naive (same day-of-week last week)
    last_wk_map = train.iloc[-7:].set_index("dow")["night_orders"].to_dict()
    pred_snaive = test["dow"].map(last_wk_map).to_numpy(dtype=float)

    # Model 2: Trend + Day-of-Week OLS
    def make_ts_X(df_in: pd.DataFrame) -> tuple[np.ndarray, list[str]]:
        cols = [np.ones(len(df_in)), df_in["t"].to_numpy(float)]
        names = ["intercept", "t"]
        for d in range(1, 7):
            cols.append((df_in["dow"].to_numpy() == d).astype(float))
            names.append(f"dow_{d}")
        return np.column_stack(cols), names

    X_tr, ts_names = make_ts_X(train)
    X_te, _ = make_ts_X(test)
    ols_tr = ols_fit(train["night_orders"].to_numpy(float), X_tr, ts_names)
    pred_ols = ols_predict_intervals(ols_tr, X_te)["mean"]

    # Model 3: Holt-Winters additive trend + additive weekly seasonality (period=7)
    pred_hw, _, _ = holt_winters_add(train["night_orders"].to_numpy(float), horizon=len(test), m=7)

    def metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict:
        err = y_true - y_pred
        return {
            "mae": round(float(np.mean(np.abs(err))), 2),
            "rmse": round(float(np.sqrt(np.mean(err ** 2))), 2),
            "mape_pct": round(float(100.0 * np.mean(np.abs(err) / y_true)), 2),
            "total_bias_pct": round(float(100.0 * (y_pred.sum() - y_true.sum()) / y_true.sum()), 2),
        }

    backtest = [
        {"model": "Seasonal Naive (lag-7)", **metrics(test["night_orders"].to_numpy(float), pred_snaive)},
        {"model": "Linear Trend + Day-of-Week OLS", **metrics(test["night_orders"].to_numpy(float), pred_ols)},
        {"model": "Holt-Winters (Add Trend + Weekly)", **metrics(test["night_orders"].to_numpy(float), pred_hw)},
    ]
    backtest_df = pd.DataFrame(backtest).sort_values("rmse").reset_index(drop=True)
    backtest_df.to_csv(PROC_DIR / "forecast_backtest.csv", index=False)

    best_model_name = backtest_df.iloc[0]["model"]

    # Refit OLS and Holt-Winters on all 56 days
    future_dates = pd.date_range("2026-11-23", periods=28, freq="D")
    future_df = pd.DataFrame({
        "date": future_dates,
        "t": np.arange(len(daily), len(daily) + 28),
        "dow": future_dates.dayofweek,
        "dow_name": future_dates.strftime("%a"),
        "week_num": 17 + np.arange(28) // 7,
    })

    X_full, _ = make_ts_X(daily)
    X_fut, _ = make_ts_X(future_df)
    ols_full = ols_fit(daily["night_orders"].to_numpy(float), X_full, ts_names)
    ols_pred = ols_predict_intervals(ols_full, X_fut)

    hw_fc, hw_resid, hw_params = holt_winters_add(daily["night_orders"].to_numpy(float), horizon=28, m=7)
    hw_resid_std = float(np.std(hw_resid[7:], ddof=1))

    if "Holt-Winters" in best_model_name:
        point_fc = np.maximum(0.0, hw_fc)
        h_scale = np.sqrt(1.0 + 0.04 * np.arange(1, 29))
        fc_lo95 = np.maximum(0.0, point_fc - 1.96 * hw_resid_std * h_scale)
        fc_hi95 = point_fc + 1.96 * hw_resid_std * h_scale
        fc_lo80 = np.maximum(0.0, point_fc - 1.2816 * hw_resid_std * h_scale)
        fc_hi80 = point_fc + 1.2816 * hw_resid_std * h_scale
    elif "OLS" in best_model_name:
        point_fc = np.maximum(0.0, ols_pred["mean"])
        fc_lo95 = np.maximum(0.0, ols_pred["lo95"])
        fc_hi95 = ols_pred["hi95"]
        fc_lo80 = np.maximum(0.0, ols_pred["lo80"])
        fc_hi80 = ols_pred["hi80"]
    else:
        last_map = daily.iloc[-7:].set_index("dow")["night_orders"].to_dict()
        point_fc = future_df["dow"].map(last_map).to_numpy(float)
        resid_s = float(np.std(test["night_orders"].to_numpy(float) - pred_snaive, ddof=1))
        fc_lo95 = np.maximum(0.0, point_fc - 1.96 * resid_s)
        fc_hi95 = point_fc + 1.96 * resid_s
        fc_lo80 = np.maximum(0.0, point_fc - 1.2816 * resid_s)
        fc_hi80 = point_fc + 1.2816 * resid_s

    future_df["forecast_orders"] = np.round(point_fc, 1)
    future_df["fc_lo80"] = np.round(fc_lo80, 1)
    future_df["fc_hi80"] = np.round(fc_hi80, 1)
    future_df["fc_lo95"] = np.round(fc_lo95, 1)
    future_df["fc_hi95"] = np.round(fc_hi95, 1)
    future_df["ols_forecast"] = np.round(np.maximum(0.0, ols_pred["mean"]), 1)
    future_df["hw_forecast"] = np.round(np.maximum(0.0, hw_fc), 1)
    future_df["model_used"] = best_model_name

    # City shares from last 4 weeks (W13-W16) for operational store staffing projection
    city_shares = (
        post_night[post_night["week_num"] >= 13]["city"].value_counts(normalize=True).to_dict()
    )
    for c in ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]:
        future_df[f"fc_{c.lower()}"] = np.round(future_df["forecast_orders"] * city_shares[c], 1)

    future_df.to_csv(PROC_DIR / "night_forecast_4w.csv", index=False)

    # Save daily actuals too for charting
    daily_export = daily[["date", "week_num", "dow_num", "dow_name", "night_orders", "orders_bengaluru", "orders_mumbai", "orders_gurugram", "orders_hyderabad", "orders_free_delivery", "orders_control", "night_gmv", "night_variable_cm"]].copy()
    daily_export["date"] = daily_export["date"].dt.strftime("%Y-%m-%d")
    daily_export.to_csv(PROC_DIR / "daily_night_actuals.csv", index=False)

    # 4-week financial projection under current mix
    fc_total_4w = float(future_df["forecast_orders"].sum())
    fixed_4w = 16 * 28 * 2300.0
    proj_cm_current_mix = fc_total_4w * vcm_night_all - fixed_4w
    # Scenario: End free delivery (all pay ₹25), assume -12.9% volume (1 / 1.1485 - 1)
    vol_no_free = fc_total_4w * (float(ctrl["post_night_orders"].mean()) / float(users["post_night_orders"].mean()))
    proj_cm_end_free = vol_no_free * vcm_night_ctrl - fixed_4w
    # Scenario: End free delivery + ₹35 night fee + consolidate lowest-util stores (12 stores instead of 16, keep 92% demand)
    forecast_summary = {
        "best_model": best_model_name,
        "backtest": backtest_df.to_dict(orient="records"),
        "ols_daily_trend_slope": round(float(ols_full["params"]["t"]), 3),
        "ols_daily_trend_p": round(float(ols_full["pvalues"]["t"]), 4),
        "total_actual_last_4w_w13_w16": int(daily[daily["week_num"] >= 13]["night_orders"].sum()),
        "total_forecast_4w_w17_w20": round(fc_total_4w, 0),
        "ci_95_total_4w": [round(float(future_df["fc_lo95"].sum()), 0), round(float(future_df["fc_hi95"].sum()), 0)],
        "city_shares_w13_w16": {k: round(float(v), 4) for k, v in city_shares.items()},
        "projected_fixed_cost_4w": round(fixed_4w, 2),
        "projected_cm_4w_status_quo": round(proj_cm_current_mix, 2),
        "projected_cm_4w_end_free_delivery": round(proj_cm_end_free, 2),
        "weekly_totals": future_df.groupby("week_num", as_index=False)[["forecast_orders", "fc_lo95", "fc_hi95"]].sum().round(0).to_dict(orient="records"),
    }
    results["forecast"] = forecast_summary

    # Weekly overall summary (W1-W16)
    wk_all = (
        orders.groupby(["week_num", "week_start_date", "day_night"], as_index=False)
        .agg(
            orders=("order_id", "count"),
            gmv=("gmv", "sum"),
            refund_gmv=("refund_gmv", "sum"),
            aov=("gmv", "mean"),
            variable_cm=("variable_cm", "sum"),
            contribution_margin=("contribution_margin", "sum"),
            on_time_pct=("is_on_time", lambda s: 100.0 * s.mean()),
        )
    )
    wk_all.to_csv(PROC_DIR / "weekly_summary.csv", index=False)

    # Save complete summary JSON
    (PROC_DIR / "results_summary.json").write_text(json.dumps(results, indent=2, default=str), encoding="utf-8")

    # Print executive highlights
    print("=== Q1–Q12 ANSWERS ===")
    for r in q_rows:
        print(f"  {r['qid']:>3s}: {r['answer']}")
    print("\n=== UNIT ECONOMICS (CITY x DAY/NIGHT) ===")
    print(ue_city[["city", "day_night", "orders", "aov", "avg_delivery_fee", "avg_net_revenue", "avg_rider_cost", "avg_night_store_cost", "avg_variable_cm", "avg_contribution_margin", "total_cm"]].to_string(index=False))
    print("\n=== BREAK-EVEN & SENSITIVITY ===")
    print(json.dumps(breakeven, indent=2))
    print("\n=== EXPERIMENT BALANCE & SRM ===")
    print({k: v for k, v in balance.items() if k in ["n_free_delivery", "n_control", "share_free_delivery_pct", "srm_chi2", "srm_p_value", "city_chi2", "city_p_value"]})
    print("\n=== EXPERIMENT READOUT ===")
    print(exp_readout_df[["metric", "free_delivery", "control", "abs_diff", "rel_lift_pct", "p_value"]].to_string(index=False))
    print("\n=== UNIT ECONOMICS OF TEST ===")
    print(json.dumps(unit_economics_of_test, indent=2))
    print("\n=== NOVELTY CHECK ===")
    print(exp_weekly_df[["week_num", "trt_orders_per_user", "ctrl_orders_per_user", "lift_pct", "p_value", "vcm_diff_per_user"]].to_string(index=False))
    print(novelty_stats)
    print("\n=== HALO / DAYTIME HABIT ANALYSIS ===")
    print({k: v for k, v in halo.items() if k != "dose_response"})
    print(dose_df.to_string(index=False))
    print("\n=== 4-WEEK FORECAST BACKTEST & SUMMARY ===")
    print(backtest_df.to_string(index=False))
    print(json.dumps({k: v for k, v in forecast_summary.items() if k != "backtest"}, indent=2))

    con.close()


if __name__ == "__main__":
    main()
