"""Builds a fully interactive, self-contained GitHub Pages site in docs/.

Outputs:
  - docs/index.html                 (8-tab interactive dashboard powered by Plotly.js + live client-side cube)
  - docs/.nojekyll                  (prevents Jekyll stripping)
  - docs/reports/CFO_Memo.pdf       (direct download link on GitHub Pages)
  - docs/reports/Full_Analysis_Report.pdf
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"
DOCS = ROOT / "docs"


def build_payload() -> dict:
    orders = pd.read_parquet(PROC / "orders_clean.parquet")
    sn = pd.read_parquet(PROC / "store_nights.parquet")
    results = json.loads((PROC / "results_summary.json").read_text(encoding="utf-8"))

    # Aggregated cube for instant client-side filtering (all 16 weeks x 4 cities x 6 hour bands x 2 exp arms)
    cube_df = (
        orders.groupby(["week_num", "city", "hour_band", "day_night", "experiment_group"], as_index=False)
        .agg(
            orders=("order_id", "count"),
            gmv=("gmv", "sum"),
            refund_gmv=("refund_gmv", "sum"),
            discount=("discount", "sum"),
            goods_gm=("goods_gross_margin", "sum"),
            delivery_fee=("delivery_fee", "sum"),
            net_rev=("net_revenue", "sum"),
            rider_cost=("rider_cost", "sum"),
            packaging_cost=("packaging_cost", "sum"),
            store_cost_alloc=("night_store_cost_alloc", "sum"),
            variable_cm=("variable_cm", "sum"),
            cm=("contribution_margin", "sum"),
            on_time_cnt=("is_on_time", "sum"),
            refund_cnt=("is_refunded", "sum"),
        )
    )
    for col in ["gmv", "refund_gmv", "discount", "goods_gm", "delivery_fee", "net_rev", "rider_cost", "packaging_cost", "store_cost_alloc", "variable_cm", "cm"]:
        cube_df[col] = cube_df[col].round(2)

    # Store-level cube (period x city x store_id x night_enabled x day_night x exp)
    store_cube = (
        orders.groupby(["is_post_launch", "city", "store_id", "night_enabled", "day_night", "experiment_group"], as_index=False)
        .agg(
            orders=("order_id", "count"),
            net_gmv=("net_gmv", "sum"),
            gmv=("gmv", "sum"),
            refund_gmv=("refund_gmv", "sum"),
            variable_cm=("variable_cm", "sum"),
            cm=("contribution_margin", "sum"),
            on_time_cnt=("is_on_time", "sum"),
        )
    )
    for col in ["net_gmv", "gmv", "refund_gmv", "variable_cm", "cm"]:
        store_cube[col] = store_cube[col].round(2)

    # Exact fixed night store cost by (week_num, city)
    sn_cube = (
        sn.groupby(["week_num", "city"], as_index=False)
        .agg(fixed_cost=("fixed_night_store_cost", "sum"), nights=("night_date", "count"))
    )

    # Control-group night baselines by city (for interactive CFO Turnaround Simulator)
    pn_ctrl = orders[(orders["is_post_launch"] == 1) & (orders["is_night"] == 1) & (orders["experiment_group"] == "control")]
    sim_base = []
    for c in ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]:
        sub = pn_ctrl[pn_ctrl["city"] == c]
        sim_base.append({
            "city": c,
            "ctrl_orders": int(len(sub)),
            "ctrl_vcm_per_order": round(float(sub["variable_cm"].mean()), 4),
            "ctrl_aov": round(float(sub["gmv"].mean()), 2),
        })

    # Precomputed exact customer-level repeat rates for key views
    def rep_info(df: pd.DataFrame) -> dict:
        cnts = df.groupby("customer_id").size()
        return {"users": int(len(cnts)), "repeat_pct": round(100.0 * float((cnts >= 2).mean()), 2) if len(cnts) else 0.0}

    post = orders[orders["is_post_launch"] == 1]
    repeat_lookup = {
        "post_all": rep_info(post),
        "post_night": rep_info(post[post["is_night"] == 1]),
        "post_day": rep_info(post[post["is_night"] == 0]),
        "pre_all": rep_info(orders[orders["is_post_launch"] == 0]),
        "all_all": rep_info(orders),
    }
    for c in ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]:
        sub = post[post["city"] == c]
        repeat_lookup[f"post_all_{c}"] = rep_info(sub)
        repeat_lookup[f"post_night_{c}"] = rep_info(sub[sub["is_night"] == 1])
        repeat_lookup[f"post_day_{c}"] = rep_info(sub[sub["is_night"] == 0])

    # Load CSV tables
    dq = pd.read_csv(PROC / "data_quality_log.csv").to_dict(orient="records")
    q12 = pd.read_csv(PROC / "q1_to_q12_answers.csv").to_dict(orient="records")
    ue_store = pd.read_csv(PROC / "unit_economics_store.csv").round(2).to_dict(orient="records")
    ue_city = pd.read_csv(PROC / "unit_economics_city.csv").to_dict(orient="records")
    exp_readout = pd.read_csv(PROC / "experiment_readout.csv").to_dict(orient="records")
    exp_weekly = pd.read_csv(PROC / "experiment_weekly.csv").to_dict(orient="records")
    exp_city = pd.read_csv(PROC / "experiment_city.csv").to_dict(orient="records")
    retention = pd.read_csv(PROC / "night_cohort_retention.csv").fillna("").to_dict(orient="records")
    halo_df = pd.read_csv(PROC / "halo_analysis.csv").round(4).to_dict(orient="records")
    daily_actuals = pd.read_csv(PROC / "daily_night_actuals.csv").to_dict(orient="records")
    forecast = pd.read_csv(PROC / "night_forecast_4w.csv").to_dict(orient="records")
    fc_bt = pd.read_csv(PROC / "forecast_backtest.csv").to_dict(orient="records")

    return {
        "cube": cube_df.to_dict(orient="records"),
        "storeCube": store_cube.to_dict(orient="records"),
        "snCube": sn_cube.to_dict(orient="records"),
        "simBase": sim_base,
        "repeatLookup": repeat_lookup,
        "dq": dq,
        "q12": q12,
        "ueStore": ue_store,
        "ueCity": ue_city,
        "expReadout": exp_readout,
        "expWeekly": exp_weekly,
        "expCity": exp_city,
        "retention": retention,
        "haloTable": halo_df,
        "haloStats": results["halo_analysis"],
        "expBalance": results["experiment"]["balance"],
        "expNovelty": results["experiment"]["novelty"],
        "expUnitEcon": results["experiment"]["unit_economics_of_test"],
        "breakeven": results["breakeven"],
        "dailyActuals": daily_actuals,
        "forecast": forecast,
        "fcBacktest": fc_bt,
        "fcSummary": results["forecast"],
    }


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Zippto Night Owl — CFO Analytics Dashboard</title>
<script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
<style>
  :root {
    --navy: #111B33;
    --indigo: #2E4BA6;
    --teal: #0F9D8A;
    --coral: #D94848;
    --amber: #E08B1F;
    --slate: #5F6B7A;
    --bg: #F4F7FB;
    --card: #FFFFFF;
    --border: #E2E8F0;
    --text: #111B33;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, sans-serif;
    background: var(--bg); color: var(--text); font-size: 14px; line-height: 1.45;
  }
  .layout { display: grid; grid-template-columns: 270px 1fr; min-height: 100vh; }
  .sidebar {
    background: #FFFFFF; border-right: 1px solid var(--border); padding: 18px 16px;
    position: sticky; top: 0; height: 100vh; overflow-y: auto;
  }
  .sidebar h3 { margin: 0 0 12px; font-size: 15px; color: var(--navy); }
  .filter-group { margin-bottom: 14px; }
  .filter-group label.title {
    display: block; font-size: 11px; font-weight: 700; text-transform: uppercase;
    letter-spacing: 0.04em; color: var(--slate); margin-bottom: 6px;
  }
  .sidebar select, .sidebar input[type="range"] { width: 100%; padding: 6px 8px; border: 1px solid var(--border); border-radius: 6px; font-size: 13px; background: #FFF; }
  .checks label { display: flex; align-items: center; gap: 6px; font-size: 12.5px; margin-bottom: 4px; cursor: pointer; }
  .main { padding: 20px 24px 48px; max-width: 1460px; }
  .hero {
    background: linear-gradient(120deg, #111B33 0%, #1E3369 62%, #2E4BA6 100%);
    color: #FFF; padding: 18px 24px; border-radius: 14px; margin-bottom: 16px;
    box-shadow: 0 4px 16px rgba(17,27,51,0.14);
  }
  .hero .pill {
    display: inline-block; background: var(--teal); color: #FFF; font-size: 11px;
    font-weight: 700; padding: 2px 10px; border-radius: 999px; letter-spacing: 0.04em; margin-bottom: 6px;
  }
  .hero h1 { margin: 0; font-size: 23px; font-weight: 700; }
  .hero p { margin: 5px 0 0; font-size: 13px; color: #D7E2FA; }
  .kpi-grid { display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 10px; margin-bottom: 16px; }
  .kpi {
    background: var(--card); border: 1px solid var(--border); border-radius: 10px;
    padding: 10px 12px; box-shadow: 0 1px 3px rgba(15,23,42,0.04);
  }
  .kpi .lbl { font-size: 11px; color: var(--slate); font-weight: 600; }
  .kpi .val { font-size: 19px; font-weight: 700; color: var(--navy); margin-top: 2px; }
  .kpi .sub { font-size: 11px; color: var(--slate); margin-top: 2px; }
  .tabs { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 16px; border-bottom: 1px solid var(--border); padding-bottom: 10px; }
  .tab-btn {
    background: #FFF; border: 1px solid var(--border); border-radius: 8px; padding: 7px 13px;
    font-size: 13px; font-weight: 600; color: var(--slate); cursor: pointer; transition: all 0.15s;
  }
  .tab-btn:hover { border-color: var(--indigo); color: var(--indigo); }
  .tab-btn.active { background: var(--indigo); color: #FFF; border-color: var(--indigo); }
  .panel { display: none; }
  .panel.active { display: block; }
  .card {
    background: var(--card); border: 1px solid var(--border); border-radius: 12px;
    padding: 16px; margin-bottom: 14px; box-shadow: 0 1px 4px rgba(15,23,42,0.04);
  }
  .card h3 { margin: 0 0 10px; font-size: 15px; color: var(--navy); }
  .grid-2 { display: grid; grid-template-columns: 1.2fr 1fr; gap: 14px; }
  .grid-eq { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }
  .grid-4 { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; }
  .grid-3 { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }
  table { width: 100%; border-collapse: collapse; font-size: 12.2px; }
  th { background: var(--navy); color: #FFF; text-align: left; padding: 7px 8px; font-weight: 600; position: sticky; top: 0; }
  td { border-bottom: 1px solid var(--border); padding: 6px 8px; vertical-align: top; }
  tr:nth-child(even) td { background: #F8FAFC; }
  .num { text-align: right; font-variant-numeric: tabular-nums; }
  .tbl-wrap { overflow-x: auto; max-height: 440px; }
  .callout { padding: 11px 14px; border-radius: 9px; margin-bottom: 12px; font-size: 13px; border-left: 4px solid; }
  .callout.warn { background: #FFFBEB; border-color: var(--amber); color: #78350F; }
  .callout.good { background: #ECFDF5; border-color: var(--teal); color: #064E3B; }
  .callout.info { background: #EEF2FF; border-color: var(--indigo); color: #1E3A8A; }
  .btn {
    display: inline-block; background: var(--indigo); color: #FFF; border: none; border-radius: 7px;
    padding: 8px 13px; font-size: 12.5px; font-weight: 600; cursor: pointer; text-decoration: none;
  }
  .btn.outline { background: #FFF; color: var(--indigo); border: 1px solid var(--indigo); }
  .btn.teal { background: var(--teal); }
  .q-chip {
    background: #F1F5F9; border: 1px solid var(--border); border-radius: 7px; padding: 7px 10px;
    font-size: 12px; text-align: left; cursor: pointer; color: var(--navy); font-weight: 500;
  }
  .q-chip:hover { border-color: var(--indigo); background: #EEF2FF; }
  pre.sql {
    background: #0F172A; color: #E2E8F0; padding: 10px 12px; border-radius: 8px;
    overflow-x: auto; font-size: 11.5px; margin: 6px 0 0; line-height: 1.45;
  }
  details { border: 1px solid var(--border); border-radius: 8px; padding: 8px 12px; margin-bottom: 8px; background: #FFF; }
  summary { cursor: pointer; font-weight: 600; font-size: 13px; color: var(--navy); }
  .sim-slider label { display: flex; justify-content: space-between; font-size: 12px; font-weight: 600; margin-bottom: 3px; }
  .chat-box { border: 1px solid var(--border); border-radius: 10px; padding: 12px; background: #F8FAFC; max-height: 520px; overflow-y: auto; margin-top: 12px; }
  .msg { padding: 10px 12px; border-radius: 9px; margin-bottom: 10px; }
  .msg.user { background: #EEF2FF; border: 1px solid #C7D2FE; font-weight: 600; }
  .msg.bot { background: #FFFFFF; border: 1px solid var(--border); }
  .chat-input { display: flex; gap: 8px; margin-top: 10px; }
  .chat-input input { flex: 1; padding: 9px 12px; border: 1px solid var(--border); border-radius: 8px; font-size: 13px; }
  .foot-note { font-size: 11.5px; color: var(--slate); border-top: 1px solid var(--border); padding-top: 10px; margin-top: 14px; }
  .pos { color: #047857; font-weight: 700; } .neg { color: #B91C1C; font-weight: 700; }
  @media (max-width: 1100px) {
    .layout { grid-template-columns: 1fr; }
    .sidebar { position: static; height: auto; border-right: none; border-bottom: 1px solid var(--border); }
    .kpi-grid { grid-template-columns: repeat(2, 1fr); }
    .grid-2, .grid-eq, .grid-4, .grid-3 { grid-template-columns: 1fr; }
  }
</style>
</head>
<body>
<div class="layout">
  <aside class="sidebar">
    <h3>🌙 Dashboard Filters</h3>
    <div class="filter-group">
      <label class="title" for="periodSel">Period</label>
      <select id="periodSel">
        <option value="post" selected>Since Launch (W9–W16)</option>
        <option value="all">All 16 Weeks (W1–W16)</option>
        <option value="pre">Pre-Launch (W1–W8)</option>
      </select>
    </div>
    <div class="filter-group">
      <label class="title">City</label>
      <div class="checks" id="cityChecks"></div>
    </div>
    <div class="filter-group">
      <label class="title">Hour Band (IST)</label>
      <div style="display:flex;gap:4px;margin-bottom:5px;">
        <button class="btn outline" style="padding:3px 7px;font-size:11px;" onclick="setBandPreset('all')">All</button>
        <button class="btn outline" style="padding:3px 7px;font-size:11px;" onclick="setBandPreset('night')">Night</button>
        <button class="btn outline" style="padding:3px 7px;font-size:11px;" onclick="setBandPreset('day')">Day</button>
      </div>
      <div class="checks" id="bandChecks"></div>
    </div>
    <div class="filter-group">
      <label class="title">Experiment Group</label>
      <div class="checks" id="expChecks">
        <label><input type="checkbox" value="free_delivery" checked /> Free Delivery (₹0 night)</label>
        <label><input type="checkbox" value="control" checked /> Control (₹25 night)</label>
      </div>
    </div>
    <div class="filter-group">
      <label class="title">Week Range: <span id="wkLabel">W9 – W16</span></label>
      <input type="range" id="wkMin" min="9" max="16" value="9" />
      <input type="range" id="wkMax" min="9" max="16" value="16" />
    </div>
    <div class="foot-note">
      <b>Definitions (questions.md)</b><br/>
      • Night = 00:00–03:59 IST<br/>
      • Launch = 28 Sep 2026 (W9)<br/>
      • Cleaned delivered orders only<br/>
      • Net Rev = 22%×(GMV−Disc)+Fee<br/>
      • Fixed night store = ₹2,300/night<br/><br/>
      <a class="btn outline" style="width:100%;text-align:center;" href="https://github.com/spandanagowda11/Zipto" target="_blank">View GitHub Repo ↗</a>
    </div>
  </aside>

  <main class="main">
    <div class="hero">
      <div class="pill">DATA VERDICT · SETTLED · LIVE ON GITHUB PAGES</div>
      <h1>Zippto Night Owl (00:00–04:00 IST) — Executive Decision Dashboard</h1>
      <p>316,981 cleaned delivered orders over 16 weeks (3 Aug – 22 Nov 2026) · 42,000 randomized users · 4 cities · 16 night-enabled dark stores</p>
    </div>

    <div class="kpi-grid" id="kpiGrid"></div>
    <div id="armNote" class="callout info" style="display:none;padding:7px 12px;font-size:12px;">
      ℹ️ Single experiment arm selected: fixed night store cost (₹2,300/store-night) is pro-rated by order share. Compare <b>variable CM</b> for causal A/B profit impact.
    </div>

    <div class="tabs" id="tabBar">
      <button class="tab-btn active" data-tab="overview">📊 Overview & Drill-Down</button>
      <button class="tab-btn" data-tab="unit">💰 Unit Economics & Simulator</button>
      <button class="tab-btn" data-tab="exp">🧪 Experiment Readout</button>
      <button class="tab-btn" data-tab="dq">🧹 Data Quality Audit</button>
      <button class="tab-btn" data-tab="q12">❓ 12 Questions & SQL</button>
      <button class="tab-btn" data-tab="cfo">📄 CFO Memo (1-Page)</button>
      <button class="tab-btn" data-tab="bonus">🚀 Bonus: Halo & Forecast</button>
      <button class="tab-btn" data-tab="chat">💬 Ask the Data</button>
    </div>

    <!-- TAB 1 -->
    <section class="panel active" id="tab-overview">
      <div class="grid-2">
        <div class="card"><div id="chartWeekly" style="height:350px;"></div></div>
        <div class="card"><div id="chartCityCM" style="height:350px;"></div></div>
      </div>
      <div class="card">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:8px;">
          <h3 style="margin:0;">🔎 City → Dark Store Drill-Down</h3>
          <select id="ddCity" style="width:190px;padding:5px 8px;border:1px solid var(--border);border-radius:6px;">
            <option value="ALL">All Cities</option>
          </select>
        </div>
        <div class="tbl-wrap" id="storeDrillTable"></div>
      </div>
    </section>

    <!-- TAB 2 -->
    <section class="panel" id="tab-unit">
      <div class="grid-eq">
        <div class="card"><div id="chartWFDay" style="height:350px;"></div></div>
        <div class="card"><div id="chartWFNight" style="height:350px;"></div></div>
      </div>
      <div class="grid-eq">
        <div class="card"><div id="chartHeatmap" style="height:350px;"></div></div>
        <div class="card"><div id="chartStores" style="height:350px;"></div></div>
      </div>
      <div class="card">
        <h3>🎛️ Interactive CFO Turnaround Simulator (8-Week Night Projection)</h3>
        <p style="font-size:12.5px;color:var(--slate);margin-top:-4px;">Uses <b>control-group baseline</b> (zero free-delivery lift; ₹25 fee = ₹61.99 avg variable CM/order) so turnaround projections are strictly conservative.</p>
        <div class="grid-4" style="margin-bottom:10px;">
          <div class="sim-slider"><label>Night Delivery Fee <span id="simFeeLbl">₹25</span></label><input type="range" id="simFee" min="0" max="50" step="5" value="25" /></div>
          <div class="sim-slider"><label>Bengaluru Stores <span id="simBlrLbl">4</span></label><input type="range" id="simBlr" min="0" max="4" step="1" value="4" /></div>
          <div class="sim-slider"><label>Mumbai Stores <span id="simMumLbl">4</span></label><input type="range" id="simMum" min="0" max="4" step="1" value="4" /></div>
          <div class="sim-slider"><label>GGN & HYD Stores (each) <span id="simSubLbl">2</span></label><input type="range" id="simSub" min="0" max="4" step="1" value="2" /></div>
        </div>
        <div class="grid-eq" style="margin-bottom:12px;">
          <div class="sim-slider"><label>Attrition Haircut (pausing 2 stores/city) <span id="simHairLbl">20%</span></label><input type="range" id="simHair" min="0" max="40" step="5" value="20" /></div>
          <div class="sim-slider"><label>Extra Demand Drop per +₹10 above ₹25 <span id="simElasLbl">-5%</span></label><input type="range" id="simElas" min="-15" max="0" step="1" value="-5" /></div>
        </div>
        <div class="grid-3" id="simKpis" style="margin-bottom:10px;"></div>
        <div class="tbl-wrap" id="simTable"></div>
        <div class="callout info" id="refundSens" style="margin-top:10px;margin-bottom:0;"></div>
      </div>
    </section>

    <!-- TAB 3 -->
    <section class="panel" id="tab-exp">
      <div class="grid-4" id="expKpis" style="margin-bottom:12px;"></div>
      <div class="callout warn">
        <b>Key Causal Finding — 100% Novelty Decay:</b> Free night delivery lifted Week 9 by <b>+36.6%</b> (p &lt; 1e−16), decayed at <b>−4.26 pp/week (p = 0.0022)</b>, and hit <b>−0.03% (p = 0.994)</b> by Week 16. Meanwhile it burned <b>₹2,63,248</b> in incremental night variable CM (<b>−₹129.20/incremental order</b>) and lowered <b>total Day + Night variable CM by −₹7.47/user (p = 0.020)</b>.
      </div>
      <div class="grid-eq">
        <div class="card"><div id="chartExpLines" style="height:340px;"></div></div>
        <div class="card"><div id="chartExpLift" style="height:340px;"></div></div>
      </div>
      <div class="card"><h3>Full A/B Readout Table (Welch t-test / Two-Proportion z-test, 95% CIs)</h3><div class="tbl-wrap" id="expReadoutTable"></div></div>
      <div class="grid-eq">
        <div class="card"><h3>Pre-Launch Balance & SRM Checks (W1–W8)</h3><div class="tbl-wrap" id="expBalTable"></div></div>
        <div class="card"><h3>Night Cohort Weekly Retention (W9–W12 Triers, %)</h3><div class="tbl-wrap" id="expRetTable"></div><p style="font-size:12px;color:var(--slate);margin-bottom:0;">Flat ~31–34% weekly retention from W+1 to W+7 confirms the night-owl segment is genuinely sticky — independent of the ₹0 waiver.</p></div>
      </div>
    </section>

    <!-- TAB 4 -->
    <section class="panel" id="tab-dq">
      <div class="callout good">
        <b>External Proof of UTC→IST Fix:</b> Adding +05:30 to all <b>102,224</b> <code>legacy_pos</code> ISO-Z rows achieves <b>100.00%</b> alignment with <code>promised_minutes</code> (<b>8,964/8,964</b> night orders = 15m; <b>43,973/43,973</b> day orders = 10m). Without this fix, <b>17,710</b> rows flip between Day and Night!
      </div>
      <div class="grid-2">
        <div class="card"><div id="chartDQWaterfall" style="height:350px;"></div></div>
        <div class="card"><div id="chartDQTraps" style="height:350px;"></div></div>
      </div>
      <div class="card"><h3>M1 Data Quality Log — Before & After Reconciliation</h3><div class="tbl-wrap" id="dqTable"></div></div>
    </section>

    <!-- TAB 5 -->
    <section class="panel" id="tab-q12">
      <div class="card">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:10px;">
          <h3 style="margin:0;">M3 Answer Table — All 12 Mandatory Questions & Verified SQLite SQL</h3>
          <button class="btn teal" onclick="downloadQ12CSV()">⬇ Download Q1–Q12 CSV</button>
        </div>
        <div class="tbl-wrap" id="q12SummaryTable"></div>
      </div>
      <div class="card"><h3>Inspect Exact SQL Queries</h3><div id="q12SqlExpanders"></div></div>
    </section>

    <!-- TAB 6 -->
    <section class="panel" id="tab-cfo">
      <div class="card">
        <div style="display:flex;gap:10px;flex-wrap:wrap;margin-bottom:12px;">
          <a class="btn" href="reports/CFO_Memo.pdf" target="_blank">📄 Open / Download 1-Page CFO Memo (PDF)</a>
          <a class="btn teal" href="reports/Full_Analysis_Report.pdf" target="_blank">📘 Open / Download Full Analysis Report (PDF)</a>
        </div>
        <div class="callout good">
          <b>DECISION:</b> Keep Night Owl live in <b>Bengaluru & Mumbai</b> (4 stores each), <b>END free night delivery immediately</b> (restore ₹25 across all users), and <b>consolidate Gurugram & Hyderabad (4 → 2 night stores each)</b>. Conservative 8-week turnaround: <b>−₹6,31,513 → +₹27,209 (~+₹42.8 lakh / year)</b>.
        </div>
        <h3>3 Pieces of Evidence</h3>
        <ol style="font-size:13.5px;line-height:1.6;">
          <li><b>Free night delivery is pure subsidy burn (Novelty Decay):</b> Pooled +14.86% lift decayed at −4.26 pp/wk (p=0.0022) from +36.6% in W9 to <b>−0.03% (p=0.994) in W16</b>. It forfeited ₹3.94L in fees, burning <b>−₹129.20/incremental order</b> and reducing Day+Night variable CM by <b>−₹7.47/user (p=0.020)</b>.</li>
          <li><b>Losses concentrate in weak Hyderabad & Gurugram dark stores:</b> ₹2,300/store-night fixed cost (₹20.61L total) + ₹58 rider + ₹7 packaging sets break-even at <b>37.1 ord/store-night</b> (@ ₹25 fee). HYD (−₹52.14/ord) & GGN (−₹50.65/ord) drive <b>83.8% of total losses</b>. Bengaluru (4 stores) already makes <b>+₹72,585</b> at control volume.</li>
          <li><b>Sticky night cohort — zero daytime halo:</b> <b>85.7%</b> of night buyers repeat (83.3% paying ₹25) with flat <b>31–34%</b> weekly retention. However, all four halo tests fail (DiD −0.053, p=0.089; ANCOVA −0.033, p=0.239; causal ITT +0.039, p=0.125). Nights must stand on their own P&amp;L.</li>
        </ol>
        <h3>30 / 60 / 90-Day Execution Plan</h3>
        <div class="grid-3">
          <div class="callout info" style="margin:0;"><b>Week 17 (Immediate):</b> Sunset ₹0 delivery waiver; restore ₹25 fee for all users (~₹49k/wk immediate savings).</div>
          <div class="callout info" style="margin:0;"><b>Weeks 17–20 (Pilot):</b> Pause 2 stores each in GGN & HYD; track SLA &amp; orders/SN vs 14,132-order forecast (MAPE 2.85%).</div>
          <div class="callout info" style="margin:0;"><b>Days 60–90 (Optimize):</b> Test ₹30–₹35 fee or ₹350 min cart (night AOV ₹475 vs ₹575 day) before new-city expansion.</div>
        </div>
      </div>
    </section>

    <!-- TAB 7 -->
    <section class="panel" id="tab-bonus">
      <div class="card">
        <h3>Bonus 1: Do Night Users Order More During the Day Too?</h3>
        <div class="grid-4" id="haloKpis" style="margin-bottom:10px;"></div>
        <div class="callout info"><b>Verdict:</b> Across naive, Difference-in-Differences, ANCOVA, and randomized ITT checks, there is <b>no statistically significant daytime habit/halo effect</b> from night ordering.</div>
        <div id="chartHalo" style="height:310px;"></div>
      </div>
      <div class="card">
        <h3>Bonus 2: 4-Week Night Demand Forecast (W17–W20: 23 Nov – 20 Dec 2026)</h3>
        <div class="grid-4" id="fcKpis" style="margin-bottom:10px;"></div>
        <div id="chartForecast" style="height:350px;"></div>
        <div class="grid-eq" style="margin-top:10px;">
          <div><h4 style="margin:0 0 6px;">Model Backtest (14-Day Holdout W15–W16)</h4><div id="fcBtTable"></div></div>
          <div><h4 style="margin:0 0 6px;">Weekly Forecast Totals (W17–W20)</h4><div id="fcWkTable"></div></div>
        </div>
      </div>
    </section>

    <!-- TAB 8 -->
    <section class="panel" id="tab-chat">
      <div class="card">
        <h3>💬 Ask the Data — Instant Offline Analytics Chat (Zero API Key Required)</h3>
        <p style="font-size:12.5px;color:var(--slate);margin-top:-4px;">Click any starter question or type your own question about cities, night vs day margin, experiment lift, novelty decay, stores, refunds, halo effect, forecast, or data cleaning.</p>
        <div class="grid-3" id="chatChips"></div>
        <div class="chat-input">
          <input id="chatText" type="text" placeholder="e.g., Which city has the worst night margin? / Show novelty trend / What is the 4-week forecast?" />
          <button class="btn" onclick="sendChat()">Ask</button>
        </div>
        <div class="chat-box" id="chatHistory">
          <div class="msg bot">👋 Ready! Ask me any question about Zippto Night Owl's <b>316,981</b> cleaned delivered orders and I'll return verified numbers, an interactive chart, and the exact SQL query.</div>
        </div>
      </div>
    </section>
  </main>
</div>

<script>
const DATA = __PAYLOAD_JSON__;
const CITIES = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"];
const BANDS = [
  "00:00-03:59 (Night)",
  "04:00-05:59 (Early AM)",
  "06:00-11:59 (Morning)",
  "12:00-17:59 (Afternoon)",
  "18:00-21:59 (Evening Peak)",
  "22:00-23:59 (Late Evening)"
];
const NAVY="#111B33", INDIGO="#2E4BA6", TEAL="#0F9D8A", CORAL="#D94848", AMBER="#E08B1F", SLATE="#64748B";
const fmtINR = v => "₹" + Number(v).toLocaleString("en-IN", {maximumFractionDigits: 0});
const fmtINR2 = v => "₹" + Number(v).toLocaleString("en-IN", {minimumFractionDigits: 2, maximumFractionDigits: 2});
const fmtInt = v => Number(v).toLocaleString("en-IN", {maximumFractionDigits: 0});

// Build filter checkboxes
document.getElementById("cityChecks").innerHTML = CITIES.map(c => `<label><input type="checkbox" value="${c}" checked /> ${c}</label>`).join("");
document.getElementById("bandChecks").innerHTML = BANDS.map(b => `<label><input type="checkbox" value="${b}" checked /> ${b}</label>`).join("");
document.getElementById("ddCity").innerHTML = `<option value="ALL">All Cities</option>` + CITIES.map(c => `<option value="${c}">${c}</option>`).join("");

function getChecked(containerId) {
  return [...document.querySelectorAll(`#${containerId} input:checked`)].map(el => el.value);
}
function setBandPreset(mode) {
  document.querySelectorAll("#bandChecks input").forEach(el => {
    if (mode === "all") el.checked = true;
    else if (mode === "night") el.checked = el.value === "00:00-03:59 (Night)";
    else el.checked = el.value !== "00:00-03:59 (Night)";
  });
  updateDashboard();
}

// Tabs
document.querySelectorAll(".tab-btn").forEach(btn => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab-btn").forEach(b => b.classList.remove("active"));
    document.querySelectorAll(".panel").forEach(p => p.classList.remove("active"));
    btn.classList.add("active");
    document.getElementById("tab-" + btn.dataset.tab).classList.add("active");
    // Trigger Plotly resize inside newly revealed tab
    document.querySelectorAll(`#tab-${btn.dataset.tab} .js-plotly-plot`).forEach(g => Plotly.Plots.resize(g));
  });
});

function syncPeriodBounds() {
  const p = document.getElementById("periodSel").value;
  const mn = document.getElementById("wkMin"), mx = document.getElementById("wkMax");
  if (p === "post") { mn.min = mx.min = 9; mn.max = mx.max = 16; mn.value = 9; mx.value = 16; }
  else if (p === "pre") { mn.min = mx.min = 1; mn.max = mx.max = 8; mn.value = 1; mx.value = 8; }
  else { mn.min = mx.min = 1; mn.max = mx.max = 16; mn.value = 1; mx.value = 16; }
}
document.getElementById("periodSel").addEventListener("change", () => { syncPeriodBounds(); updateDashboard(); });
["cityChecks", "bandChecks", "expChecks"].forEach(id => document.getElementById(id).addEventListener("change", updateDashboard));
document.getElementById("wkMin").addEventListener("input", updateDashboard);
document.getElementById("wkMax").addEventListener("input", updateDashboard);
document.getElementById("ddCity").addEventListener("change", updateDashboard);

function makeTable(headers, rows, numericCols = []) {
  let html = `<table><thead><tr>${headers.map((h, i) => `<th class="${numericCols.includes(i) ? 'num' : ''}">${h}</th>`).join("")}</tr></thead><tbody>`;
  rows.forEach(r => {
    html += `<tr>${r.map((cell, i) => `<td class="${numericCols.includes(i) ? 'num' : ''}">${cell}</td>`).join("")}</tr>`;
  });
  return html + "</tbody></table>";
}

function updateDashboard() {
  const cities = getChecked("cityChecks");
  const bands = getChecked("bandChecks");
  const exps = getChecked("expChecks");
  let wMin = parseInt(document.getElementById("wkMin").value, 10);
  let wMax = parseInt(document.getElementById("wkMax").value, 10);
  if (wMin > wMax) { const t = wMin; wMin = wMax; wMax = t; }
  document.getElementById("wkLabel").textContent = `W${wMin} – W${wMax}`;

  const rows = DATA.cube.filter(r =>
    cities.includes(r.city) && bands.includes(r.hour_band) && exps.includes(r.experiment_group) &&
    r.week_num >= wMin && r.week_num <= wMax
  );
  const nightInc = bands.includes("00:00-03:59 (Night)");
  const singleArm = exps.length === 1;
  document.getElementById("armNote").style.display = (singleArm && nightInc) ? "block" : "none";

  const sum = (arr, k) => arr.reduce((a, b) => a + b[k], 0);
  const nOrd = sum(rows, "orders");
  const gmv = sum(rows, "gmv"), refGmv = sum(rows, "refund_gmv"), netGmv = gmv - refGmv;
  const vcm = sum(rows, "variable_cm");
  let fixedCost = 0;
  if (nightInc && wMax >= 9) {
    if (singleArm) fixedCost = sum(rows, "store_cost_alloc");
    else fixedCost = sum(DATA.snCube.filter(s => cities.includes(s.city) && s.week_num >= Math.max(9, wMin) && s.week_num <= wMax), "fixed_cost");
  }
  const totalCm = vcm - fixedCost;
  const aov = nOrd ? gmv / nOrd : 0;
  const cmOrd = nOrd ? totalCm / nOrd : 0;
  const onTime = nOrd ? 100 * sum(rows, "on_time_cnt") / nOrd : 0;
  const refRate = gmv ? 100 * refGmv / gmv : 0;

  // Lookup exact customer repeat rate where precomputed
  let repText = "—", repSub = "exact slice";
  const p = document.getElementById("periodSel").value;
  const cKey = cities.length === 1 ? `_${cities[0]}` : "";
  const wKey = (bands.length === 1 && bands[0].startsWith("00:00")) ? "night" : ((!nightInc && bands.length === 5) ? "day" : "all");
  const lk = DATA.repeatLookup[`${p}_${wKey}${cKey}`] || (cKey === "" && p === "all" && wKey === "all" ? DATA.repeatLookup.all_all : null);
  if (lk) { repText = lk.repeat_pct.toFixed(1) + "%"; repSub = fmtInt(lk.users) + " users"; }
  else { repText = "See City/Win"; repSub = "precomputed exact"; }

  const kpis = [
    ["Delivered Orders", fmtInt(nOrd), `W${wMin}–W${wMax}`],
    ["Net GMV", "₹" + (netGmv / 1e7).toFixed(2) + " Cr", "Gross ₹" + (gmv / 1e7).toFixed(2) + " Cr"],
    ["AOV (GMV)", fmtINR2(aov), "per delivered order"],
    ["Margin / Order", fmtINR2(cmOrd), "Total ₹" + (totalCm / 1e5).toFixed(1) + "L"],
    ["Repeat Rate (2+)", repText, repSub],
    ["On-Time SLA", onTime.toFixed(1) + "%", "within promise"],
    ["Refund Rate", refRate.toFixed(2) + "%", fmtINR(refGmv)],
  ];
  document.getElementById("kpiGrid").innerHTML = kpis.map(([l, v, s]) => `<div class="kpi"><div class="lbl">${l}</div><div class="val">${v}</div><div class="sub">${s}</div></div>`).join("");

  // Weekly stacked bar
  const wks = [...new Set(rows.map(r => r.week_num))].sort((a, b) => a - b);
  const wkDay = wks.map(w => sum(rows.filter(r => r.week_num === w && r.day_night === "Day"), "orders"));
  const wkNgt = wks.map(w => sum(rows.filter(r => r.week_num === w && r.day_night === "Night"), "orders"));
  Plotly.newPlot("chartWeekly", [
    {x: wks.map(w => "W" + w), y: wkDay, name: "Day", type: "bar", marker: {color: TEAL}},
    {x: wks.map(w => "W" + w), y: wkNgt, name: "Night", type: "bar", marker: {color: INDIGO}}
  ], {title: "Weekly Delivered Orders (Day vs Night)", barmode: "stack", margin: {t: 42, b: 36, l: 50, r: 15}}, {responsive: true});

  // City CM bar
  const cDay = CITIES.map(c => { const s = rows.filter(r => r.city === c && r.day_night === "Day"); const n = sum(s, "orders"); return n ? sum(s, "cm") / n : 0; });
  const cNgt = CITIES.map(c => { const s = rows.filter(r => r.city === c && r.day_night === "Night"); const n = sum(s, "orders"); return n ? sum(s, "cm") / n : 0; });
  Plotly.newPlot("chartCityCM", [
    {x: CITIES, y: cDay, name: "Day", type: "bar", marker: {color: TEAL}, text: cDay.map(v => v ? "₹" + v.toFixed(1) : ""), textposition: "outside"},
    {x: CITIES, y: cNgt, name: "Night", type: "bar", marker: {color: CORAL}, text: cNgt.map(v => v ? "₹" + v.toFixed(1) : ""), textposition: "outside"}
  ], {title: "Margin / Order by City (Day vs Night)", barmode: "group", margin: {t: 42, b: 36, l: 48, r: 15}, yaxis: {title: "₹ / Order"}}, {responsive: true});

  // Store Drill-Down Table (uses storeCube matching Period, City, Exp, Night/Day)
  const ddCity = document.getElementById("ddCity").value;
  const sRows = DATA.storeCube.filter(r =>
    (p === "all" || (p === "post" ? r.is_post_launch === 1 : r.is_post_launch === 0)) &&
    cities.includes(r.city) && (ddCity === "ALL" || r.city === ddCity) &&
    exps.includes(r.experiment_group) &&
    ((r.day_night === "Night" && nightInc) || (r.day_night === "Day" && bands.some(b => !b.startsWith("00:00"))))
  );
  const byStore = {};
  sRows.forEach(r => {
    const k = r.store_id;
    if (!byStore[k]) byStore[k] = {store_id: k, city: r.city, ne: r.night_enabled ? "Yes" : "No", orders: 0, night_ord: 0, gmv: 0, net_gmv: 0, ref: 0, vcm: 0, cm: 0, ot: 0};
    byStore[k].orders += r.orders;
    if (r.day_night === "Night") byStore[k].night_ord += r.orders;
    byStore[k].gmv += r.gmv; byStore[k].net_gmv += r.net_gmv; byStore[k].ref += r.refund_gmv;
    byStore[k].vcm += r.variable_cm; byStore[k].cm += r.cm; byStore[k].ot += r.on_time_cnt;
  });
  const stList = Object.values(byStore).sort((a, b) => (a.cm / Math.max(1, a.orders)) - (b.cm / Math.max(1, b.orders)));
  document.getElementById("storeDrillTable").innerHTML = makeTable(
    ["Store ID", "City", "Night Store", "Orders", "Night Ord", "Net GMV", "AOV", "Var CM/Ord", "CM/Ord", "Total CM", "SLA %", "Refund %"],
    stList.map(s => [
      `<b>${s.store_id}</b>`, s.city, s.ne, fmtInt(s.orders), fmtInt(s.night_ord), fmtINR(s.net_gmv),
      fmtINR2(s.gmv / s.orders), fmtINR2(s.vcm / s.orders),
      `<span class="${s.cm >= 0 ? 'pos' : 'neg'}">${fmtINR2(s.cm / s.orders)}</span>`,
      fmtINR(s.cm), (100 * s.ot / s.orders).toFixed(1) + "%", (100 * s.ref / s.gmv).toFixed(2) + "%"
    ]),
    [3, 4, 5, 6, 7, 8, 9, 10, 11]
  );

  // Unit Economics Waterfalls (Day & Night)
  [["Day", "chartWFDay"], ["Night", "chartWFNight"]].forEach(([dn, elId]) => {
    const s = rows.filter(r => r.day_night === dn);
    const n = sum(s, "orders");
    if (!n) { Plotly.newPlot(elId, [], {title: `${dn} Orders Bridge (no rows)`}); return; }
    const gm = sum(s, "goods_gm") / n, fee = sum(s, "delivery_fee") / n;
    const rid = -sum(s, "rider_cost") / n, pkg = -sum(s, "packaging_cost") / n;
    const stc = -sum(s, "store_cost_alloc") / n, cmv = gm + fee + rid + pkg + stc;
    Plotly.newPlot(elId, [{
      type: "waterfall", orientation: "v",
      measure: ["relative", "relative", "total", "relative", "relative", "relative", "total"],
      x: ["Goods GM", "Delivery Fee", "Net Rev", "Rider Cost", "Packaging", "Night Store", "CM / Order"],
      y: [gm, fee, 0, rid, pkg, stc, 0],
      text: [`₹${gm.toFixed(1)}`, `+₹${fee.toFixed(1)}`, `₹${(gm + fee).toFixed(1)}`, `₹${rid.toFixed(1)}`, `₹${pkg.toFixed(1)}`, `₹${stc.toFixed(1)}`, `₹${cmv.toFixed(1)}`],
      textposition: "outside",
      increasing: {marker: {color: TEAL}}, decreasing: {marker: {color: CORAL}}, totals: {marker: {color: cmv >= 0 ? NAVY : "#8B1E3F"}}
    }], {title: `${dn} Orders Bridge (n = ${fmtInt(n)})`, yaxis: {title: "₹ / Order", range: [-60, 165]}, margin: {t: 42, b: 40, l: 48, r: 15}}, {responsive: true});
  });

  // Hour Band x City Heatmap
  const presentBands = BANDS.filter(b => bands.includes(b));
  const zMat = presentBands.map(b => CITIES.map(c => {
    const s = rows.filter(r => r.hour_band === b && r.city === c);
    const n = sum(s, "orders");
    return n ? Number((sum(s, "cm") / n).toFixed(1)) : null;
  }));
  Plotly.newPlot("chartHeatmap", [{
    type: "heatmap", x: CITIES, y: presentBands, z: zMat, colorscale: "RdYlGn", zmid: 0,
    text: zMat.map(row => row.map(v => v === null ? "" : "₹" + v.toFixed(1))), texttemplate: "%{text}", hoverongaps: false
  }], {title: "Avg CM / Order (₹) — Hour Band × City", margin: {t: 42, b: 36, l: 150, r: 15}}, {responsive: true});
}

// Static + Interactive Simulator Tabs
function initStaticViews() {
  // 16-store scatter
  const st = DATA.ueStore;
  const xs = Array.from({length: 60}, (_, i) => 16 + i * 0.8);
  const vcmAll = DATA.breakeven.vcm_per_night_order_all;
  const traces = CITIES.map((c, idx) => {
    const sub = st.filter(r => r.city === c);
    return {
      x: sub.map(r => r.orders_per_store_night), y: sub.map(r => r.avg_cm_per_order),
      text: sub.map(r => `${r.store_id} (${c}): ${r.orders_per_store_night} ord/SN, ₹${r.avg_cm_per_order}/ord`),
      mode: "markers", name: c, marker: {size: sub.map(r => Math.max(9, r.night_orders / 170)), color: [INDIGO, TEAL, CORAL, AMBER][idx], line: {color: "#FFF", width: 1}}
    };
  });
  traces.push({x: xs, y: xs.map(x => vcmAll - 2300 / x), mode: "lines", name: "Break-even curve", line: {color: NAVY, dash: "dash", width: 1.5}});
  Plotly.newPlot("chartStores", traces, {
    title: "All 16 Night-Enabled Stores: Utilization vs CM/Order",
    xaxis: {title: "Orders / Store-Night"}, yaxis: {title: "CM / Order (₹)"},
    shapes: [{type: "line", x0: 15, x1: 65, y0: 0, y1: 0, line: {color: CORAL, dash: "dot"}}],
    margin: {t: 42, b: 42, l: 48, r: 15}, legend: {orientation: "h", y: -0.22}
  }, {responsive: true});

  // Refund sensitivity
  const be = DATA.breakeven;
  document.getElementById("refundSens").innerHTML =
    `<b>Refund Accounting Sensitivity (Night CM/Order):</b> Base <code>cost_sheet.json</code> = <b>₹${be.refund_sensitivity_night_cm_base.toFixed(2)}</b> · ` +
    `22% margin clawback on refunded GMV = <b>₹${be.refund_sensitivity_night_cm_22pct_clawback.toFixed(2)}</b> · ` +
    `100% unrecovered refund loss = <b>₹${be.refund_sensitivity_night_cm_100pct_loss.toFixed(2)}</b>.`;

  // Experiment tab
  const bal = DATA.expBalance, nov = DATA.expNovelty, uet = DATA.expUnitEcon, ew = DATA.expWeekly;
  const w16 = ew[ew.length - 1];
  document.getElementById("expKpis").innerHTML = [
    ["Sample Split (SRM)", `${fmtInt(bal.n_free_delivery)} / ${fmtInt(bal.n_control)}`, `p = ${bal.srm_p_value.toFixed(3)} (PASS)`],
    ["Overall 8w Lift (Q12)", "+14.86%", "p = 1.66e-10 (MISLEADING)"],
    ["Week 16 Lift", `${w16.lift_pct >= 0 ? '+' : ''}${w16.lift_pct.toFixed(2)}%`, `p = ${w16.p_value.toFixed(3)} (DECAYED)`],
    ["Incr. Cost / Incr. Order", fmtINR2(uet.incremental_vcm_per_incremental_order_inr), `Fee waived ${fmtINR(uet.fee_waived_total_inr)}`]
  ].map(([l, v, s]) => `<div class="kpi"><div class="lbl">${l}</div><div class="val">${v}</div><div class="sub">${s}</div></div>`).join("");

  Plotly.newPlot("chartExpLines", [
    {x: ew.map(r => "W" + r.week_num), y: ew.map(r => r.trt_orders_per_user), name: "Free Delivery (₹0)", mode: "lines+markers", line: {color: INDIGO, width: 2.5}},
    {x: ew.map(r => "W" + r.week_num), y: ew.map(r => r.ctrl_orders_per_user), name: "Control (₹25)", mode: "lines+markers", line: {color: SLATE, width: 2.5}}
  ], {title: "Weekly Night Orders / Assigned User (W9–W16)", yaxis: {title: "Orders / User"}, margin: {t: 42, b: 36, l: 55, r: 15}}, {responsive: true});

  Plotly.newPlot("chartExpLift", [
    {x: [...ew.map(r => "W" + r.week_num), ...ew.slice().reverse().map(r => "W" + r.week_num)],
     y: [...ew.map(r => r.lift_ci_hi_pct), ...ew.slice().reverse().map(r => r.lift_ci_lo_pct)],
     fill: "toself", fillcolor: "rgba(15,157,138,0.18)", line: {color: "rgba(0,0,0,0)"}, name: "95% CI"},
    {x: ew.map(r => "W" + r.week_num), y: ew.map(r => r.lift_pct), name: "Weekly Lift %",
     mode: "lines+markers+text", text: ew.map(r => (r.lift_pct >= 0 ? "+" : "") + r.lift_pct.toFixed(1) + "%"),
     textposition: "top center", line: {color: TEAL, width: 2.5}}
  ], {title: `Novelty Decay: ${nov.lift_slope_pct_per_week.toFixed(2)} pp/wk (p = ${nov.lift_slope_p_value.toFixed(4)})`,
      yaxis: {title: "Lift (%)"}, shapes: [{type: "line", x0: "W9", x1: "W16", y0: 0, y1: 0, line: {color: CORAL, dash: "dash"}}],
      margin: {t: 42, b: 36, l: 48, r: 15}}, {responsive: true});

  document.getElementById("expReadoutTable").innerHTML = makeTable(
    ["Metric", "Scope", "Free Deliv", "Control", "Diff", "Lift %", "p-value"],
    DATA.expReadout.map(r => [r.metric, r.scope, r.free_delivery.toFixed(4), r.control.toFixed(4),
      (r.abs_diff >= 0 ? "+" : "") + r.abs_diff.toFixed(4),
      (r.rel_lift_pct >= 0 ? "+" : "") + r.rel_lift_pct.toFixed(2) + "%",
      Number(r.p_value).toExponential(2)]),
    [2, 3, 4, 5, 6]
  );

  document.getElementById("expBalTable").innerHTML = makeTable(
    ["Check", "Free Deliv", "Control", "p-value", "Status"],
    [
      ["Sample Ratio (SRM)", `${fmtInt(bal.n_free_delivery)} (${bal.share_free_delivery_pct.toFixed(2)}%)`, fmtInt(bal.n_control), bal.srm_p_value.toFixed(4), "PASS"],
      ["City Mix (χ²)", "4 cities", "4 cities", bal.city_p_value.toFixed(4), "PASS"],
      ["Pre-Launch Day Ord/User", bal.pre_day_orders_per_user.t_mean.toFixed(3), bal.pre_day_orders_per_user.c_mean.toFixed(3), bal.pre_day_orders_per_user.p_value.toFixed(4), "PASS"],
      ["Pre-Launch Day GMV/User", fmtINR(bal.pre_day_gmv_per_user.t_mean), fmtINR(bal.pre_day_gmv_per_user.c_mean), bal.pre_day_gmv_per_user.p_value.toFixed(4), "PASS"],
      ["Account Tenure (days)", bal.tenure_days.t_mean.toFixed(1), bal.tenure_days.c_mean.toFixed(1), bal.tenure_days.p_value.toFixed(4), "WATCH (−3.0d)"]
    ], [3]
  );

  const retCols = Object.keys(DATA.retention[0]);
  document.getElementById("expRetTable").innerHTML = makeTable(
    retCols.map(c => c.replace("cohort_week", "Cohort").replace("cohort_size", "Size").replace("wk_plus_", "W+")),
    DATA.retention.map(r => retCols.map(c => r[c] === "" ? "—" : (c.startsWith("wk_") ? r[c] + "%" : r[c]))),
    [1,2,3,4,5,6,7,8]
  );

  // DQ Tab
  Plotly.newPlot("chartDQWaterfall", [{
    type: "waterfall", orientation: "v",
    measure: ["absolute", "relative", "relative", "relative", "relative", "total"],
    x: ["Raw CSV", "Duplicates", "Test (QA)", "Refunds (-R)", "Cancelled", "Clean Delivered"],
    y: [340249, -3702, -900, -10005, -8661, 0],
    text: ["340,249", "−3,702", "−900", "−10,005", "−8,661", "316,981"], textposition: "outside",
    decreasing: {marker: {color: CORAL}}, totals: {marker: {color: TEAL}}
  }], {title: "Row Reconciliation: Raw → Clean Delivered Orders", yaxis: {range: [0, 395000]}, margin: {t: 42, b: 42, l: 60, r: 15}}, {responsive: true});

  Plotly.newPlot("chartDQTraps", [{
    type: "bar", orientation: "h",
    y: ["City spelling mismatch", "UTC rows (+05:30)", "Day/Night UTC flips", "Refunds cross Day/Night", "Hidden canonical dupes"],
    x: [102359, 102224, 17710, 4303, 2569],
    text: ["102,359", "102,224", "17,710", "4,303", "2,569"], textposition: "outside",
    marker: {color: [INDIGO, INDIGO, CORAL, AMBER, CORAL]}
  }], {title: "Silent Data Traps Caught Before Analysis", yaxis: {autorange: "reversed"}, xaxis: {range: [0, 128000]}, margin: {t: 42, b: 36, l: 155, r: 20}}, {responsive: true});

  document.getElementById("dqTable").innerHTML = makeTable(
    ["ID", "Issue", "Rows Affected", "Before", "After", "Fix & Impact"],
    DATA.dq.map(r => [`<b>${r.issue_id}</b>`, r.issue, fmtInt(r.rows_affected_raw), fmtInt(r.rows_before), fmtInt(r.rows_after), r.fix]),
    [2, 3, 4]
  );

  // Q12 Tab
  document.getElementById("q12SummaryTable").innerHTML = makeTable(
    ["#", "Business Question", "Verified Answer"],
    DATA.q12.map(r => [`<b>${r.qid}</b>`, r.question, r.answer])
  );
  document.getElementById("q12SqlExpanders").innerHTML = DATA.q12.map(r =>
    `<details><summary>${r.qid}: ${r.question} — <span style="color:var(--indigo);">${r.answer}</span></summary><pre class="sql">${r.sql_query.replace(/</g,"&lt;")}</pre></details>`
  ).join("");

  // Bonus Tab
  const h = DATA.haloStats;
  document.getElementById("haloKpis").innerHTML = [
    ["Naive Post Diff", `${h.naive_post_day_orders.diff >= 0 ? '+' : ''}${h.naive_post_day_orders.diff.toFixed(3)} ord`, `p = ${h.naive_post_day_orders.p_value.toFixed(3)} (n.s.)`],
    ["Obs. DiD (Post−Pre)", `${h.did_delta_day_orders.diff.toFixed(3)} ord`, `p = ${h.did_delta_day_orders.p_value.toFixed(3)} (n.s.)`],
    ["ANCOVA (City+Tenure)", `${h.ancova_coef_is_night_user.toFixed(3)} ord`, `p = ${h.ancova_p_value.toFixed(3)} (n.s.)`],
    ["Causal ITT (Δ Day)", `+${h.itt_delta_day_orders_coef.toFixed(3)} ord`, `p = ${h.itt_delta_day_orders_p.toFixed(3)} (n.s.)`]
  ].map(([l, v, s]) => `<div class="kpi"><div class="lbl">${l}</div><div class="val">${v}</div><div class="sub">${s}</div></div>`).join("");

  Plotly.newPlot("chartHalo", [
    {x: DATA.haloTable.map(r => r.night_bucket), y: DATA.haloTable.map(r => r.pre_day_orders), name: "Pre-Launch Day (W1–W8)", type: "bar", marker: {color: SLATE}},
    {x: DATA.haloTable.map(r => r.night_bucket), y: DATA.haloTable.map(r => r.post_day_orders), name: "Post-Launch Day (W9–W16)", type: "bar", marker: {color: INDIGO}}
  ], {title: "Mean Day Orders per User by Night Usage Bucket", barmode: "group", yaxis: {title: "Day Orders / User"}, margin: {t: 40, b: 38, l: 48, r: 15}}, {responsive: true});

  const fcs = DATA.fcSummary, da = DATA.dailyActuals, fc = DATA.forecast;
  document.getElementById("fcKpis").innerHTML = [
    ["Best Model (Holdout)", "Holt-Winters", `MAPE ${fcs.backtest[0].mape_pct.toFixed(2)}%`],
    ["W17–W20 Forecast", fmtInt(fcs.total_forecast_4w_w17_w20), `95% PI [${fmtInt(fcs.ci_95_total_4w[0])}, ${fmtInt(fcs.ci_95_total_4w[1])}]`],
    ["Status-Quo 4w CM", fmtINR(fcs.projected_cm_4w_status_quo), "current subsidy mix"],
    ["End Free Deliv 4w CM", fmtINR(fcs.projected_cm_4w_end_free_delivery), `+${fmtINR(fcs.projected_cm_4w_end_free_delivery - fcs.projected_cm_4w_status_quo)} better`]
  ].map(([l, v, s]) => `<div class="kpi"><div class="lbl">${l}</div><div class="val">${v}</div><div class="sub">${s}</div></div>`).join("");

  Plotly.newPlot("chartForecast", [
    {x: da.map(r => r.date), y: da.map(r => r.night_orders), name: "Actual (W9–W16)", mode: "lines", line: {color: NAVY, width: 2}},
    {x: [...fc.map(r => r.date), ...fc.slice().reverse().map(r => r.date)], y: [...fc.map(r => r.fc_hi95), ...fc.slice().reverse().map(r => r.fc_lo95)],
     fill: "toself", fillcolor: "rgba(46,75,166,0.12)", line: {color: "rgba(0,0,0,0)"}, name: "95% PI"},
    {x: [...fc.map(r => r.date), ...fc.slice().reverse().map(r => r.date)], y: [...fc.map(r => r.fc_hi80), ...fc.slice().reverse().map(r => r.fc_lo80)],
     fill: "toself", fillcolor: "rgba(46,75,166,0.24)", line: {color: "rgba(0,0,0,0)"}, name: "80% PI"},
    {x: fc.map(r => r.date), y: fc.map(r => r.forecast_orders), name: "Forecast (Holt-Winters)", mode: "lines", line: {color: INDIGO, width: 2.5}}
  ], {title: "Daily Night Orders: Actuals + 28-Day Forecast (W17–W20)", yaxis: {title: "Daily Night Orders"}, margin: {t: 40, b: 40, l: 50, r: 15}}, {responsive: true});

  document.getElementById("fcBtTable").innerHTML = makeTable(
    ["Model", "MAE", "RMSE", "MAPE %", "Bias %"],
    DATA.fcBacktest.map(r => [r.model, r.mae, r.rmse, r.mape_pct + "%", (r.total_bias_pct >= 0 ? "+" : "") + r.total_bias_pct + "%"]), [1,2,3,4]
  );
  document.getElementById("fcWkTable").innerHTML = makeTable(
    ["Week", "Forecast Orders", "95% PI Low", "95% PI High"],
    fcs.weekly_totals.map(r => ["W" + r.week_num, fmtInt(r.forecast_orders), fmtInt(r.fc_lo95), fmtInt(r.fc_hi95)]), [1,2,3]
  );
}

// Interactive CFO Turnaround Simulator
function updateSimulator() {
  const fee = +document.getElementById("simFee").value;
  const blr = +document.getElementById("simBlr").value;
  const mum = +document.getElementById("simMum").value;
  const sub = +document.getElementById("simSub").value;
  const hair = +document.getElementById("simHair").value;
  const elas = +document.getElementById("simElas").value;
  document.getElementById("simFeeLbl").textContent = "₹" + fee;
  document.getElementById("simBlrLbl").textContent = blr;
  document.getElementById("simMumLbl").textContent = mum;
  document.getElementById("simSubLbl").textContent = sub;
  document.getElementById("simHairLbl").textContent = hair + "%";
  document.getElementById("simElasLbl").textContent = elas + "%";

  const scale = 42000 / 20902;
  const storesMap = {Bengaluru: blr, Mumbai: mum, Gurugram: sub, Hyderabad: sub};
  const simRows = DATA.simBase.map(b => {
    const ns = storesMap[b.city];
    const baseVol = b.ctrl_orders * scale;
    const feeDelta = fee - 25;
    const feeMult = feeDelta > 0 ? Math.max(0.2, 1 + (feeDelta / 10) * (elas / 100)) : 1;
    const storeMult = ns === 4 ? 1 : (ns === 0 ? 0 : Math.max(0.2, 1 - (hair / 100) * ((4 - ns) / 2)));
    const vol = ns === 0 ? 0 : baseVol * storeMult * feeMult;
    const fixed = ns * 56 * 2300;
    const vcm = b.ctrl_vcm_per_order + feeDelta;
    const cm8w = vol * vcm - fixed;
    return {city: b.city, ns, vol, vcm, fixed, cm8w};
  });
  const totCm = simRows.reduce((a, b) => a + b.cm8w, 0);
  const actualCm = -631513.43;
  const swing = totCm - actualCm;
  document.getElementById("simKpis").innerHTML = [
    ["Actual W9–W16 Night CM", fmtINR(actualCm), "29,343 orders"],
    ["Simulated 8-Week Night CM", fmtINR(totCm), (swing >= 0 ? "+" : "") + fmtINR(swing) + " swing"],
    ["Annualized Run-Rate Swing", fmtINR(swing * 6.5) + " / yr", "52w / 8w = 6.5×"]
  ].map(([l, v, s]) => `<div class="kpi"><div class="lbl">${l}</div><div class="val">${v}</div><div class="sub">${s}</div></div>`).join("");

  document.getElementById("simTable").innerHTML = makeTable(
    ["City", "Active Stores", "Proj. 8w Orders", "Var CM / Ord", "Fixed Cost (8w)", "Proj. 8w CM"],
    simRows.map(r => [r.city, r.ns, fmtInt(r.vol), fmtINR2(r.vcm), fmtINR(r.fixed), `<span class="${r.cm8w >= 0 ? 'pos' : 'neg'}">${fmtINR(r.cm8w)}</span>`]),
    [1,2,3,4,5]
  );
}
["simFee","simBlr","simMum","simSub","simHair","simElas"].forEach(id => document.getElementById(id).addEventListener("input", updateSimulator));

function downloadQ12CSV() {
  const esc = s => `"${String(s).replace(/"/g,'""')}"`;
  const csv = "qid,question,answer,sql_query\n" + DATA.q12.map(r => [r.qid, r.question, r.answer, r.sql_query].map(esc).join(",")).join("\n");
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([csv], {type: "text/csv"}));
  a.download = "q1_to_q12_answers.csv";
  a.click();
}

// Offline "Ask the Data" Chat Engine
const STARTERS = [
  "Which city has the worst night contribution margin per order?",
  "Compare margin per order between night and day",
  "What is the free delivery experiment lift?",
  "Show weekly novelty decay trend",
  "Which dark stores lose the most money at night?",
  "What is the refund rate for night vs day?",
  "Do night users order more during the day too?",
  "What is the 4-week night demand forecast?",
  "How many duplicate rows and UTC rows were fixed?"
];
document.getElementById("chatChips").innerHTML = STARTERS.map((q, i) => `<button class="q-chip" onclick="runChat('${q.replace(/'/g,"\\'")}')">${q}</button>`).join("");
document.getElementById("chatText").addEventListener("keydown", e => { if (e.key === "Enter") sendChat(); });
function sendChat() { const el = document.getElementById("chatText"); if (el.value.trim()) { runChat(el.value.trim()); el.value = ""; } }

function runChat(q) {
  const ql = q.toLowerCase();
  let title = "", summary = "", sql = "", tbl = "";
  if (ql.includes("worst") || (ql.includes("city") && ql.includes("night") && ql.includes("margin"))) {
    const sub = DATA.ueCity.filter(r => r.day_night === "Night").sort((a,b) => a.avg_contribution_margin - b.avg_contribution_margin);
    title = "Night Contribution Margin by City (Worst → Best)";
    summary = `<b>${sub[0].city}</b> has the most negative contribution margin per night order at <b>₹${sub[0].avg_contribution_margin.toFixed(2)}/order</b> (total night CM: ${fmtINR(sub[0].total_cm)}).`;
    sql = DATA.q12[6].sql_query;
    tbl = makeTable(["City","Orders","Var CM/Ord","Store Cost/Ord","CM/Ord","Total CM"], sub.map(r => [r.city, fmtInt(r.orders), fmtINR2(r.avg_variable_cm), fmtINR2(r.avg_night_store_cost), fmtINR2(r.avg_contribution_margin), fmtINR(r.total_cm)]), [1,2,3,4,5]);
  } else if (ql.includes("novelty") || (ql.includes("week") && ql.includes("trend"))) {
    title = "Weekly Novelty Decay (W9–W16)";
    summary = `Free-delivery lift decayed at <b>${DATA.expNovelty.lift_slope_pct_per_week.toFixed(2)} pp/week (p = ${DATA.expNovelty.lift_slope_p_value.toFixed(4)})</b>: from <b>+36.57%</b> in W9 down to <b>−0.03% (p = 0.994)</b> in W16.`;
    sql = "SELECT week_num, experiment_group, COUNT(*) AS night_orders FROM clean_orders_enriched WHERE is_post_launch=1 AND is_night=1 GROUP BY 1, 2 ORDER BY 1, 2;";
    tbl = makeTable(["Week","Free Ord/U","Ctrl Ord/U","Lift %","p-value","VCM Diff/U"], DATA.expWeekly.map(r => ["W"+r.week_num, r.trt_orders_per_user.toFixed(4), r.ctrl_orders_per_user.toFixed(4), (r.lift_pct>=0?"+":"")+r.lift_pct.toFixed(2)+"%", Number(r.p_value).toExponential(2), (r.vcm_diff_per_user>=0?"+":"")+"₹"+r.vcm_diff_per_user.toFixed(2)]), [1,2,3,4,5]);
  } else if (ql.includes("experiment") || ql.includes("lift") || ql.includes("free delivery")) {
    title = "Free-Delivery Experiment Summary (Q12)";
    summary = `Free delivery: <b>0.7467</b> vs Control: <b>0.6501</b> night orders/assigned user (<b>+14.86% lift</b>, p = 1.66e−10) — but incremental night variable CM is <b>−₹12.48/user (−₹129.20/incremental order)</b>.`;
    sql = DATA.q12[11].sql_query;
    tbl = makeTable(["Metric","Free Deliv","Control","Lift %","p-value"], DATA.expReadout.slice(0,12).map(r => [r.metric, r.free_delivery.toFixed(4), r.control.toFixed(4), (r.rel_lift_pct>=0?"+":"")+r.rel_lift_pct.toFixed(2)+"%", Number(r.p_value).toExponential(2)]), [1,2,3,4]);
  } else if (ql.includes("store")) {
    const s = DATA.ueStore.slice(0, 8);
    title = "Bottom 8 Night-Enabled Dark Stores";
    summary = `Worst store is <b>${s[0].store_id} (${s[0].city})</b> at <b>₹${s[0].avg_cm_per_order.toFixed(2)}/order</b> (${s[0].orders_per_store_night} ord/SN). Only <b>SBEN01</b> is already profitable (+₹0.2/order).`;
    sql = "SELECT store_id, city, night_orders, orders_per_store_night, avg_cm_per_order, total_cm FROM unit_economics_store ORDER BY avg_cm_per_order ASC;";
    tbl = makeTable(["Store","City","Orders","Ord/SN","CM/Ord","Total CM"], s.map(r => [r.store_id, r.city, fmtInt(r.night_orders), r.orders_per_store_night, fmtINR2(r.avg_cm_per_order), fmtINR(r.total_cm)]), [2,3,4,5]);
  } else if (ql.includes("forecast") || ql.includes("4-week") || ql.includes("predict")) {
    const f = DATA.fcSummary;
    title = "4-Week Night Demand Forecast (W17–W20)";
    summary = `Projected <b>${fmtInt(f.total_forecast_4w_w17_w20)} night orders</b> (95% PI: ${fmtInt(f.ci_95_total_4w[0])}–${fmtInt(f.ci_95_total_4w[1])}) using <b>${f.best_model}</b> (MAPE 2.85%). Ending free delivery improves 4w CM from ${fmtINR(f.projected_cm_4w_status_quo)} to ${fmtINR(f.projected_cm_4w_end_free_delivery)}.`;
    sql = "SELECT date, week_num, dow_name, night_orders FROM vw_daily_night_demand ORDER BY date;";
    tbl = makeTable(["Week","Forecast Orders","95% PI Low","95% PI High"], f.weekly_totals.map(r => ["W"+r.week_num, fmtInt(r.forecast_orders), fmtInt(r.fc_lo95), fmtInt(r.fc_hi95)]), [1,2,3]);
  } else if (ql.includes("halo") || ql.includes("during the day")) {
    const h = DATA.haloStats;
    title = "Daytime Halo / Habit Effect Analysis";
    summary = `No statistically significant daytime habit lift: Naive diff <b>+0.002 ord (p=0.96)</b>, Obs DiD <b>${h.did_delta_day_orders.diff.toFixed(3)} (p=0.089)</b>, ANCOVA <b>${h.ancova_coef_is_night_user.toFixed(3)} (p=0.239)</b>, Causal ITT <b>+${h.itt_delta_day_orders_coef.toFixed(3)} (p=0.125)</b>.`;
    sql = "SELECT CASE WHEN post_night_orders>=1 THEN 'Night Trier' ELSE 'Day-Only' END, AVG(pre_day_orders), AVG(post_day_orders) FROM user_level_panel GROUP BY 1;";
    tbl = makeTable(["Night Bucket","Users","Pre Day Ord","Post Day Ord","Δ Day Ord"], DATA.haloTable.map(r => [r.night_bucket, fmtInt(r.users), r.pre_day_orders.toFixed(3), r.post_day_orders.toFixed(3), (r.delta_day_orders>=0?"+":"")+r.delta_day_orders.toFixed(3)]), [1,2,3,4]);
  } else if (ql.includes("duplicate") || ql.includes("utc") || ql.includes("clean")) {
    title = "Data Quality Cleaning Reconciliation (Q10 & Q11)";
    summary = `Converted <b>102,224</b> UTC rows to IST (17,710 Day/Night flips), removed <b>3,702</b> duplicate rows (1,133 exact + 2,569 canonical), removed <b>900</b> unique QA test orders, separated <b>10,005</b> refund rows & <b>8,661</b> cancelled → <b>316,981</b> clean delivered orders.`;
    sql = DATA.q12[9].sql_query + "\n\n" + DATA.q12[10].sql_query;
    tbl = makeTable(["ID","Issue","Rows Affected","Before → After"], DATA.dq.map(r => [r.issue_id, r.issue, fmtInt(r.rows_affected_raw), `${fmtInt(r.rows_before)} → ${fmtInt(r.rows_after)}`]), [2]);
  } else if (ql.includes("refund")) {
    title = "Refund Rate: Night vs Day (Q9)";
    summary = `Night refund rate is <b>2.72%</b> vs Day <b>1.81%</b> (joined by original order timestamp — 4,303 refunds cross Day/Night due to the exact 6h lag!).`;
    sql = DATA.q12[8].sql_query;
    tbl = makeTable(["City","Window","Orders","Refund Rate %"], DATA.ueCity.map(r => [r.city, r.day_night, fmtInt(r.orders), r.refund_rate_pct + "%"]), [2,3]);
  } else {
    title = "Night vs Day Comparison (Q4, Q5, Q6, Q9)";
    summary = `<b>Night (29,343 orders, 16.89%):</b> AOV ₹475.08 · On-time 80.31% · Refund 2.72% · CM/order <b>−₹21.52</b>.<br/><b>Day (144,383 orders, 83.11%):</b> AOV ₹575.30 · On-time 66.58% · Refund 1.81% · CM/order <b>+₹97.17</b>.`;
    sql = DATA.q12[5].sql_query;
    tbl = makeTable(["#","Question","Answer"], DATA.q12.slice(0,9).map(r => [r.qid, r.question, r.answer]));
  }
  const box = document.getElementById("chatHistory");
  const entry = `<div class="msg user">${q.replace(/</g,"&lt;")}</div><div class="msg bot"><div style="font-weight:700;color:var(--navy);margin-bottom:4px;">${title}</div><div style="margin-bottom:8px;">${summary}</div><div class="tbl-wrap">${tbl}</div><details style="margin-top:8px;margin-bottom:0;"><summary>View executed SQL</summary><pre class="sql">${sql.replace(/</g,"&lt;")}</pre></details></div>`;
  box.innerHTML = entry + box.innerHTML;
}

updateDashboard();
initStaticViews();
updateSimulator();
</script>
</body>
</html>
"""


def main() -> None:
    DOCS.mkdir(parents=True, exist_ok=True)
    (DOCS / "reports").mkdir(parents=True, exist_ok=True)
    (DOCS / ".nojekyll").write_text("", encoding="utf-8")

    # Copy PDFs so download links work directly on GitHub Pages
    for pdf in ["CFO_Memo.pdf", "Full_Analysis_Report.pdf"]:
        src = REPORTS / pdf
        if src.exists():
            shutil.copy2(src, DOCS / "reports" / pdf)

    payload = build_payload()
    payload_json = json.dumps(payload, separators=(",", ":"))
    html = HTML_TEMPLATE.replace("__PAYLOAD_JSON__", payload_json)
    out_file = DOCS / "index.html"
    out_file.write_text(html, encoding="utf-8")
    # Also write root index.html + .nojekyll so GitHub Pages works whether set to /(root) OR /docs
    (ROOT / "index.html").write_text(html, encoding="utf-8")
    (ROOT / ".nojekyll").write_text("", encoding="utf-8")
    print(f"Built {out_file} and {ROOT / 'index.html'} ({out_file.stat().st_size / 1024:.1f} KB)")
    print(f"Copied PDFs to {DOCS / 'reports'}")


if __name__ == "__main__":
    main()
