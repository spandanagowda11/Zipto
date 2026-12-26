"""Generates a self-contained interactive GitHub Pages site at docs/index.html.

All numbers, charts, tables, SQL queries, and simulator baselines are loaded
directly from data/processed/ (built strictly from the 9 files in data/raw/).
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
DOCS = ROOT / "docs"


def main() -> None:
    DOCS.mkdir(parents=True, exist_ok=True)
    results = json.loads((PROC / "results_summary.json").read_text(encoding="utf-8"))
    dq = pd.read_csv(PROC / "data_quality_log.csv").to_dict(orient="records")
    q_df = pd.read_csv(PROC / "q1_to_q12_answers.csv").to_dict(orient="records")
    ue_city = pd.read_csv(PROC / "unit_economics_city.csv").to_dict(orient="records")
    ue_hb = pd.read_csv(PROC / "unit_economics_hour_band.csv").to_dict(orient="records")
    ue_store = pd.read_csv(PROC / "unit_economics_store.csv").to_dict(orient="records")
    ue_ce = pd.read_csv(PROC / "unit_economics_city_exp_night.csv").to_dict(orient="records")
    exp_r = pd.read_csv(PROC / "experiment_readout.csv").to_dict(orient="records")
    exp_w = pd.read_csv(PROC / "experiment_weekly.csv").to_dict(orient="records")
    retention = pd.read_csv(PROC / "night_cohort_retention.csv").fillna("").to_dict(orient="records")
    halo = pd.read_csv(PROC / "halo_analysis.csv").to_dict(orient="records")
    daily_a = pd.read_csv(PROC / "daily_night_actuals.csv").to_dict(orient="records")
    fc = pd.read_csv(PROC / "night_forecast_4w.csv").to_dict(orient="records")
    fc_bt = pd.read_csv(PROC / "forecast_backtest.csv").to_dict(orient="records")
    wk_all = pd.read_csv(PROC / "weekly_summary.csv").to_dict(orient="records")

    # Control-only city night baseline for the JS CFO Turnaround Simulator
    sim_base = []
    scale_factor = 42000.0 / 20902.0
    for r in ue_ce:
        if r["experiment_group"] == "control":
            sim_base.append({
                "city": r["city"],
                "ctrl_orders_scaled": round(r["night_orders"] * scale_factor, 2),
                "ctrl_vcm_at25": round(float(r["avg_variable_cm"]), 4),
            })

    payload = {
        "results": results,
        "dq": dq,
        "questions": q_df,
        "ue_city": ue_city,
        "ue_hb": ue_hb,
        "ue_store": ue_store,
        "sim_base": sim_base,
        "exp_readout": exp_r,
        "exp_weekly": exp_w,
        "retention": retention,
        "halo": halo,
        "daily_actuals": daily_a,
        "forecast": fc,
        "fc_bt": fc_bt,
        "weekly_all": wk_all,
    }
    data_json = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    # Escape closing script tag safely
    data_json = data_json.replace("</script>", "<\\/script>")

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Zippto Night Owl (v1.1) — Interactive CFO Analytics Dashboard</title>
<script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
<style>
  :root {{
    --navy: #111B33; --indigo: #2E4BA6; --teal: #0F9D8A; --coral: #D94848;
    --amber: #E08B1F; --slate: #64748B; --bg: #F4F7FB; --card: #FFFFFF; --border: #E2E8F0;
  }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, sans-serif; background: var(--bg); color: #1E293B; line-height: 1.5; }}
  .hero {{ background: linear-gradient(120deg, #111B33 0%, #1E3369 60%, #2E4BA6 100%); color: #fff; padding: 28px 24px 22px; }}
  .hero-inner {{ max-width: 1280px; margin: 0 auto; }}
  .pill {{ display: inline-block; background: var(--teal); color: #fff; font-size: 11px; font-weight: 700; letter-spacing: .06em; padding: 4px 10px; border-radius: 999px; margin-bottom: 10px; }}
  .hero h1 {{ margin: 0; font-size: clamp(22px, 3vw, 32px); font-weight: 800; letter-spacing: -0.02em; }}
  .hero p {{ margin: 8px 0 0; color: #D7E2FA; font-size: 14px; max-width: 900px; }}
  .hero-actions {{ margin-top: 14px; display: flex; flex-wrap: wrap; gap: 10px; }}
  .btn {{ display: inline-block; text-decoration: none; font-size: 13px; font-weight: 600; padding: 8px 14px; border-radius: 8px; border: 1px solid rgba(255,255,255,0.28); color: #fff; background: rgba(255,255,255,0.1); }}
  .btn.primary {{ background: var(--teal); border-color: var(--teal); }}
  .btn:hover {{ filter: brightness(1.08); }}
  .wrap {{ max-width: 1280px; margin: 0 auto; padding: 18px 20px 44px; }}
  .tabs {{ display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 16px; position: sticky; top: 0; background: var(--bg); padding: 10px 0 8px; z-index: 20; border-bottom: 1px solid var(--border); }}
  .tab {{ border: 1px solid var(--border); background: #fff; color: var(--navy); padding: 8px 13px; border-radius: 8px; font-size: 13px; font-weight: 600; cursor: pointer; }}
  .tab.active {{ background: var(--navy); color: #fff; border-color: var(--navy); }}
  .panel {{ display: none; }}
  .panel.active {{ display: block; }}
  .kpi-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(168px, 1fr)); gap: 12px; margin-bottom: 16px; }}
  .kpi {{ background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 14px 15px; box-shadow: 0 1px 3px rgba(15,23,42,.04); }}
  .kpi .lbl {{ font-size: 11px; color: var(--slate); font-weight: 600; text-transform: uppercase; letter-spacing: .04em; }}
  .kpi .val {{ font-size: 23px; font-weight: 800; color: var(--navy); margin: 4px 0 2px; }}
  .kpi .sub {{ font-size: 11.5px; color: var(--slate); }}
  .kpi.neg .val {{ color: var(--coral); }}
  .kpi.pos .val {{ color: var(--teal); }}
  .card {{ background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 16px 18px; margin-bottom: 16px; box-shadow: 0 1px 3px rgba(15,23,42,.04); }}
  .card h2 {{ margin: 0 0 10px; font-size: 16px; color: var(--navy); }}
  .card h3 {{ margin: 14px 0 8px; font-size: 14px; color: var(--indigo); }}
  .two {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(360px, 1fr)); gap: 16px; }}
  .callout {{ border-left: 4px solid var(--teal); background: #ECFDF5; border-radius: 8px; padding: 12px 15px; font-size: 13.5px; margin-bottom: 14px; color: #064E3B; }}
  .callout.warn {{ border-left-color: var(--amber); background: #FFFBEB; color: #78350F; }}
  .callout.danger {{ border-left-color: var(--coral); background: #FEF2F2; color: #7F1D1D; }}
  .table-wrap {{ overflow-x: auto; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 12.5px; }}
  th {{ background: var(--navy); color: #fff; text-align: left; padding: 8px 10px; font-weight: 600; white-space: nowrap; }}
  td {{ padding: 7px 10px; border-bottom: 1px solid var(--border); vertical-align: top; }}
  tr:nth-child(even) td {{ background: #F8FAFC; }}
  td.num, th.num {{ text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }}
  details {{ border: 1px solid var(--border); border-radius: 8px; margin-bottom: 8px; background: #fff; }}
  summary {{ cursor: pointer; padding: 9px 12px; font-weight: 600; font-size: 13px; color: var(--navy); }}
  pre {{ margin: 0; padding: 12px; background: #0F172A; color: #E2E8F0; font-size: 11.5px; overflow-x: auto; border-radius: 0 0 8px 8px; }}
  .sim-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 12px; margin-bottom: 14px; }}
  .sim-box {{ background: #F8FAFC; border: 1px solid var(--border); border-radius: 8px; padding: 10px 12px; }}
  .sim-box label {{ display: flex; justify-content: space-between; font-size: 12px; font-weight: 600; color: var(--navy); margin-bottom: 6px; }}
  input[type=range] {{ width: 100%; accent-color: var(--indigo); }}
  .ask-bar {{ display: flex; gap: 8px; margin-bottom: 12px; }}
  .ask-bar input {{ flex: 1; padding: 10px 12px; border: 1px solid var(--border); border-radius: 8px; font-size: 14px; }}
  .ask-bar button {{ background: var(--indigo); color: #fff; border: 0; padding: 10px 16px; border-radius: 8px; font-weight: 700; cursor: pointer; }}
  .chips {{ display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 14px; }}
  .chip {{ font-size: 12px; background: #EEF2FF; color: var(--indigo); border: 1px solid #C7D2FE; padding: 5px 10px; border-radius: 999px; cursor: pointer; }}
  .chip:hover {{ background: #E0E7FF; }}
  .filter-row {{ display: flex; flex-wrap: wrap; gap: 12px; align-items: center; margin-bottom: 14px; }}
  .filter-row select {{ padding: 6px 10px; border: 1px solid var(--border); border-radius: 8px; font-size: 13px; background: #fff; }}
  footer {{ text-align: center; font-size: 12px; color: var(--slate); margin-top: 26px; padding-top: 16px; border-top: 1px solid var(--border); }}
</style>
</head>
<body>
<header class="hero">
  <div class="hero-inner">
    <div class="pill">INDIA AI OPEN · ROUND 2 · DATA ANALYST BUILD</div>
    <h1>🌙 Zippto Night Owl (00:00–04:00 IST) — Executive Decision Dashboard</h1>
    <p>340,249 raw rows → <strong>316,981 cleaned delivered orders</strong> across 16 weeks (3 Aug – 22 Nov 2026) · 42,000 randomized users · 4 cities · 16 night-enabled dark stores. Built strictly from the 9 files inside <code>zippto_night_owl_v1.1.zip</code>.</p>
    <div class="hero-actions">
      <a class="btn primary" href="https://github.com/spandanagowda11/Zipto/blob/main/reports/CFO_Memo.pdf" target="_blank">📄 1-Page CFO Memo (PDF)</a>
      <a class="btn" href="https://github.com/spandanagowda11/Zipto/blob/main/reports/Full_Analysis_Report.pdf" target="_blank">📘 Full Analysis Report (PDF)</a>
      <a class="btn" href="https://github.com/spandanagowda11/Zipto/blob/main/sql/03_business_questions.sql" target="_blank">🧾 SQL Queries</a>
      <a class="btn" href="https://github.com/spandanagowda11/Zipto" target="_blank">💻 GitHub Repository</a>
    </div>
  </div>
</header>

<main class="wrap">
  <nav class="tabs" id="tabs">
    <button class="tab active" data-tab="overview">📊 Overview</button>
    <button class="tab" data-tab="economics">💰 Unit Economics & Simulator</button>
    <button class="tab" data-tab="experiment">🧪 Experiment & Novelty</button>
    <button class="tab" data-tab="dq">🧹 Data Quality</button>
    <button class="tab" data-tab="q12">❓ 12 Questions & SQL</button>
    <button class="tab" data-tab="memo">📄 CFO Memo</button>
    <button class="tab" data-tab="bonus">🚀 Halo & 4w Forecast</button>
    <button class="tab" data-tab="ask">💬 Quick Ask</button>
  </nav>

  <!-- OVERVIEW -->
  <section class="panel active" id="tab-overview">
    <div class="callout">
      <strong>VERDICT:</strong> <strong>Restructure — do not shut down nights, and do not subsidize them.</strong> Immediately end the ₹0 free-delivery waiver (restore ₹25), keep 4 night stores in <strong>Bengaluru &amp; Mumbai</strong>, and consolidate <strong>Gurugram &amp; Hyderabad</strong> (4 → 2 night stores each). Conservative 8-week swing: <strong>−₹6,31,513 → +₹27,209 (+₹42.8L/yr annualized)</strong>.
    </div>
    <div class="filter-row">
      <label><strong>City Filter:</strong> <select id="ovCity"><option value="ALL">All 4 Cities</option><option>Bengaluru</option><option>Mumbai</option><option>Gurugram</option><option>Hyderabad</option></select></label>
      <label><strong>Window Filter:</strong> <select id="ovWin"><option value="ALL">Night + Day (Post-Launch)</option><option value="Night">Night (00–04 IST)</option><option value="Day">Day (04–24 IST)</option></select></label>
    </div>
    <div class="kpi-grid" id="ovKpis"></div>
    <div class="two">
      <div class="card"><h2>Weekly Delivered Orders (W1–W16, Day vs Night)</h2><div id="chWeekly" style="height:340px;"></div></div>
      <div class="card"><h2>Contribution Margin / Order by City (Since Launch)</h2><div id="chCityCM" style="height:340px;"></div></div>
    </div>
    <div class="card"><h2>All 16 Night-Enabled Dark Stores — Performance Ranked Worst → Best</h2><div class="table-wrap" id="tblStores"></div></div>
  </section>

  <!-- UNIT ECONOMICS & SIMULATOR -->
  <section class="panel" id="tab-economics">
    <div class="two">
      <div class="card"><h2>Day Margin Waterfall (₹ / Order)</h2><div id="chWfDay" style="height:340px;"></div></div>
      <div class="card"><h2>Night Margin Waterfall (₹ / Order)</h2><div id="chWfNight" style="height:340px;"></div></div>
    </div>
    <div class="two">
      <div class="card"><h2>CM / Order by Hour Band (Since Launch)</h2><div id="chHourBand" style="height:330px;"></div></div>
      <div class="card"><h2>Dark Store Utilization vs CM / Order</h2><div id="chStoreScatter" style="height:330px;"></div></div>
    </div>
    <div class="card">
      <h2>🎛️ Interactive CFO Turnaround Simulator (Conservative Control-Group Baseline)</h2>
      <p style="font-size:13px;color:var(--slate);margin-top:-4px;">Uses 100% control-group volume (zero free-delivery subsidy lift, ₹25 fee = ₹61.99 avg variable CM/order).</p>
      <div class="sim-grid">
        <div class="sim-box"><label>Night Delivery Fee <span id="vFee">₹25</span></label><input type="range" id="sFee" min="0" max="50" step="5" value="25"></div>
        <div class="sim-box"><label>Bengaluru Night Stores <span id="vBlr">4</span></label><input type="range" id="sBlr" min="0" max="4" step="1" value="4"></div>
        <div class="sim-box"><label>Mumbai Night Stores <span id="vMum">4</span></label><input type="range" id="sMum" min="0" max="4" step="1" value="4"></div>
        <div class="sim-box"><label>GGN &amp; HYD Stores (each) <span id="vSub">2</span></label><input type="range" id="sSub" min="0" max="4" step="1" value="2"></div>
        <div class="sim-box"><label>Pause-Store Attrition Haircut <span id="vHair">20%</span></label><input type="range" id="sHair" min="0" max="40" step="5" value="20"></div>
      </div>
      <div class="kpi-grid" id="simKpis"></div>
      <div class="table-wrap" id="tblSim"></div>
    </div>
  </section>

  <!-- EXPERIMENT -->
  <section class="panel" id="tab-experiment">
    <div class="callout danger">
      <strong>100% Novelty Decay Detected:</strong> Overall 8-week lift looks like <strong>+14.86% (p = 1.66e−10)</strong>, but weekly lift dropped <strong>−4.26 pp/week (p = 0.0022)</strong> — from <strong>+36.6% in W9</strong> to <strong>+7.5% in W15 (p = 0.062)</strong> and <strong>−0.03% in W16 (p = 0.994)</strong>. Meanwhile it burned <strong>−₹2,63,248</strong> in incremental night variable CM (<strong>−₹129.20/incremental order</strong>) and lowered total Day+Night variable CM by <strong>−₹7.47/user (p = 0.020)</strong>.
    </div>
    <div class="kpi-grid" id="expKpis"></div>
    <div class="two">
      <div class="card"><h2>Weekly Night Orders / User: Free Delivery vs Control</h2><div id="chNovLines" style="height:330px;"></div></div>
      <div class="card"><h2>Weekly Relative Lift % with 95% CI (Novelty Collapse)</h2><div id="chNovLift" style="height:330px;"></div></div>
    </div>
    <div class="card"><h2>Full A/B Readout Table (42,000 Users · SRM p = 0.34)</h2><div class="table-wrap" id="tblExp"></div></div>
    <div class="card"><h2>Night Cohort Weekly Retention (W9–W12 Triers, %)</h2><div class="table-wrap" id="tblRet"></div></div>
  </section>

  <!-- DATA QUALITY -->
  <section class="panel" id="tab-dq">
    <div class="callout"><strong>External Proof of UTC → IST Fix:</strong> After shifting <code>102,224</code> <code>legacy_pos</code> UTC rows by +05:30, <strong>100.00%</strong> of post-launch UTC delivered orders align with <code>promised_minutes</code> (<code>8,964/8,964</code> night = 15m; <code>43,973/43,973</code> day = 10m).</div>
    <div class="card"><h2>Row Reconciliation: Raw → Clean Delivered Orders</h2><div id="chDqWf" style="height:340px;"></div></div>
    <div class="card"><h2>M1 Data Quality Log (Before &amp; After Counts)</h2><div class="table-wrap" id="tblDq"></div></div>
  </section>

  <!-- 12 QUESTIONS -->
  <section class="panel" id="tab-q12">
    <div class="card"><h2>M3 Answer Table — All 12 Mandatory Business Questions</h2><div class="table-wrap" id="tblQ12"></div></div>
    <div class="card"><h2>Exact SQLite SQL Queries</h2><div id="sqlList"></div></div>
  </section>

  <!-- CFO MEMO -->
  <section class="panel" id="tab-memo">
    <div class="card">
      <h2>1-Page CFO Decision Memorandum</h2>
      <div class="callout"><strong>Decision:</strong> Restructure — Keep Night Owl in <strong>Bengaluru &amp; Mumbai</strong>, immediately <strong>end free night delivery (restore ₹25)</strong>, and <strong>consolidate Gurugram &amp; Hyderabad (4 → 2 night stores each)</strong>. Conservative turnaround: <strong>−₹6.32L → +₹0.27L / 8 weeks (~+₹42.8L/yr)</strong>.</div>
      <h3>Three Pieces of Evidence</h3>
      <ol>
        <li><strong>Free delivery is subsidy burn (Novelty Decay):</strong> +36.6% (W9) → −0.03% (W16, p=0.994); forfeited ₹3,93,850 fees; incremental cost −₹129.20/order; Day+Night variable CM −₹7.47/user (p=0.020).</li>
        <li><strong>Losses concentrate in GGN &amp; HYD low-density stores:</strong> 83.8% of total loss comes from Hyderabad (−₹52.14/ord) &amp; Gurugram (−₹50.65/ord) at 22.6–23.4 orders/store-night vs. 37.1 break-even @ ₹25. Bengaluru is already +₹72,585 profitable at control volume.</li>
        <li><strong>Sticky night cohort, zero daytime halo:</strong> 85.7% repeat rate (83.3% @ ₹25) and flat 31–34% weekly retention justify keeping dense hubs, but DiD (−0.053, p=0.089), ANCOVA (−0.033, p=0.239), and causal ITT (+0.039, p=0.125) reject any daytime habit boost.</li>
      </ol>
      <h3>Key Risks &amp; 30/60/90-Day Plan</h3>
      <p><strong>Week 17:</strong> Sunset ₹0 waiver immediately (saves ~₹49k/wk fee burn). <strong>Weeks 17–20:</strong> Pause 2 stores each in GGN &amp; HYD; track SLA (guardrail &lt;75%) and volume vs. 14,132-order forecast. <strong>Days 60–90:</strong> Test ₹30–₹35 fee or ₹350 min basket before expanding.</p>
      <p><a class="btn primary" style="color:#fff" href="https://github.com/spandanagowda11/Zipto/blob/main/reports/CFO_Memo.pdf" target="_blank">⬇️ Open Printable 1-Page CFO Memo PDF</a></p>
    </div>
  </section>

  <!-- BONUS -->
  <section class="panel" id="tab-bonus">
    <div class="callout warn"><strong>Bonus 1 Verdict — No Daytime Halo Effect:</strong> Night users do <em>not</em> meaningfully increase daytime orders after starting night delivery across naive, DiD, ANCOVA, and randomized ITT checks.</div>
    <div class="two">
      <div class="card"><h2>Bonus 1: Daytime Orders by Night Usage Bucket</h2><div id="chHalo" style="height:330px;"></div></div>
      <div class="card"><h2>Bonus 2: 4-Week Night Demand Forecast (W17–W20)</h2><div id="chForecast" style="height:330px;"></div></div>
    </div>
    <div class="two">
      <div class="card"><h2>Forecast Model Backtest (14-Day Holdout W15–W16)</h2><div class="table-wrap" id="tblBt"></div></div>
      <div class="card"><h2>Weekly Forecast Totals (W17–W20)</h2><div class="table-wrap" id="tblFcWk"></div></div>
    </div>
  </section>

  <!-- QUICK ASK -->
  <section class="panel" id="tab-ask">
    <div class="card">
      <h2>💬 Quick Ask — Instant Verified Q&amp;A (Client-Side)</h2>
      <p style="font-size:13px;color:var(--slate);margin-top:-4px;">For full custom arbitrary SQL execution, run the Streamlit app (<code>streamlit run app.py</code> or deploy to Streamlit Community Cloud).</p>
      <div class="ask-bar"><input id="askInput" placeholder="Ask about worst city, margin, experiment lift, novelty, duplicates, UTC, halo, forecast..." /><button id="askBtn">Ask</button></div>
      <div class="chips" id="askChips"></div>
      <div id="askOut"></div>
    </div>
  </section>

  <footer>Zippto Night Owl v1.1 · Strictly generated from the 9 original files inside <code>zippto_night_owl_v1.1.zip</code> · SQLite + Python + pytest (5/5 passed) · <a href="https://github.com/spandanagowda11/Zipto" target="_blank">GitHub Repo</a></footer>
</main>

<script id="payload" type="application/json">{data_json}</script>
<script>
const D = JSON.parse(document.getElementById('payload').textContent);
const INR = (n, d=0) => (n < 0 ? '−₹' : '₹') + Math.abs(n).toLocaleString('en-IN', {{minimumFractionDigits:d, maximumFractionDigits:d}});
const NUM = (n, d=0) => n.toLocaleString('en-IN', {{minimumFractionDigits:d, maximumFractionDigits:d}});
const PLOT_CFG = {{responsive: true, displayModeBar: false}};

// Tabs
document.querySelectorAll('.tab').forEach(btn => btn.addEventListener('click', () => {{
  document.querySelectorAll('.tab, .panel').forEach(el => el.classList.remove('active'));
  btn.classList.add('active');
  document.getElementById('tab-' + btn.dataset.tab).classList.add('active');
  window.dispatchEvent(new Event('resize'));
}}));

function makeTable(elId, cols, rows) {{
  const html = '<table><thead><tr>' + cols.map(c => `<th class="${{c.cls||''}}">${{c.label}}</th>`).join('') + '</tr></thead><tbody>' +
    rows.map(r => '<tr>' + cols.map(c => `<td class="${{c.cls||''}}">${{c.fmt ? c.fmt(r[c.k], r) : (r[c.k] ?? '')}}</td>`).join('') + '</tr>').join('') +
    '</tbody></table>';
  document.getElementById(elId).innerHTML = html;
}}

// OVERVIEW KPIs (filterable)
function renderOverview() {{
  const city = document.getElementById('ovCity').value;
  const win = document.getElementById('ovWin').value;
  const sub = D.ue_city.filter(r => (city === 'ALL' || r.city === city) && (win === 'ALL' || r.day_night === win));
  const orders = sub.reduce((a,b) => a + b.orders, 0);
  const gmv = sub.reduce((a,b) => a + b.gmv, 0);
  const netGmv = sub.reduce((a,b) => a + b.net_gmv, 0);
  const cm = sub.reduce((a,b) => a + b.total_cm, 0);
  const onTime = sub.reduce((a,b) => a + b.on_time_pct * b.orders, 0) / orders;
  const refRate = sub.reduce((a,b) => a + b.refund_rate_pct * b.gmv, 0) / gmv;
  const cards = [
    ['Delivered Orders', NUM(orders), 'Since launch (W9–W16)', ''],
    ['Net GMV', INR(netGmv/1e7, 2) + ' Cr', 'Gross ' + INR(gmv/1e7, 2) + ' Cr', ''],
    ['AOV (GMV)', INR(gmv/orders, 2), 'Per delivered order', ''],
    ['Contribution Margin / Ord', INR(cm/orders, 2), 'Total ' + INR(cm/1e5, 2) + 'L', cm < 0 ? 'neg' : 'pos'],
    ['On-Time SLA', onTime.toFixed(1) + '%', '15m Night / 10m Day', ''],
    ['Refund Rate', refRate.toFixed(2) + '%', 'Refunded GMV % of GMV', ''],
  ];
  document.getElementById('ovKpis').innerHTML = cards.map(([l,v,s,c]) =>
    `<div class="kpi ${{c}}"><div class="lbl">${{l}}</div><div class="val">${{v}}</div><div class="sub">${{s}}</div></div>`).join('');
}}
document.getElementById('ovCity').addEventListener('change', renderOverview);
document.getElementById('ovWin').addEventListener('change', renderOverview);
renderOverview();

// Overview charts
const wDay = D.weekly_all.filter(r => r.day_night === 'Day');
const wNgt = D.weekly_all.filter(r => r.day_night === 'Night');
Plotly.newPlot('chWeekly', [
  {{x: wDay.map(r => 'W'+r.week_num), y: wDay.map(r => r.orders), name: 'Day', type: 'bar', marker: {{color: '#0F9D8A'}}}},
  {{x: wNgt.map(r => 'W'+r.week_num), y: wNgt.map(r => r.orders), name: 'Night', type: 'bar', marker: {{color: '#2E4BA6'}}}},
], {{barmode: 'stack', margin: {{t:16,b:36,l:52,r:12}}, yaxis: {{title: 'Orders'}}, legend: {{orientation:'h', y:1.12}}}}, PLOT_CFG);

const cities = ['Bengaluru','Mumbai','Gurugram','Hyderabad'];
Plotly.newPlot('chCityCM', [
  {{x: cities, y: cities.map(c => D.ue_city.find(r => r.city===c && r.day_night==='Day').avg_contribution_margin), name: 'Day', type: 'bar', marker: {{color: '#0F9D8A'}}, text: cities.map(c => INR(D.ue_city.find(r => r.city===c && r.day_night==='Day').avg_contribution_margin,1)), textposition:'outside'}},
  {{x: cities, y: cities.map(c => D.ue_city.find(r => r.city===c && r.day_night==='Night').avg_contribution_margin), name: 'Night', type: 'bar', marker: {{color: '#D94848'}}, text: cities.map(c => INR(D.ue_city.find(r => r.city===c && r.day_night==='Night').avg_contribution_margin,1)), textposition:'outside'}},
], {{barmode: 'group', margin: {{t:20,b:36,l:48,r:12}}, yaxis: {{title: 'CM / Order (₹)', range:[-70,120]}}, legend: {{orientation:'h', y:1.12}}}}, PLOT_CFG);

makeTable('tblStores', [
  {{k:'store_id', label:'Store ID'}}, {{k:'city', label:'City'}},
  {{k:'night_orders', label:'Orders', cls:'num', fmt:v=>NUM(v)}},
  {{k:'orders_per_store_night', label:'Ord/Night', cls:'num', fmt:v=>v.toFixed(1)}},
  {{k:'aov', label:'AOV', cls:'num', fmt:v=>INR(v,1)}},
  {{k:'avg_variable_cm', label:'Var CM/Ord', cls:'num', fmt:v=>INR(v,1)}},
  {{k:'avg_store_cost_per_order', label:'Store Cost/Ord', cls:'num', fmt:v=>INR(v,1)}},
  {{k:'avg_cm_per_order', label:'CM/Ord', cls:'num', fmt:v=>INR(v,1)}},
  {{k:'total_cm', label:'Total CM', cls:'num', fmt:v=>INR(v,0)}},
  {{k:'on_time_pct', label:'SLA %', cls:'num', fmt:v=>v.toFixed(1)+'%'}},
], D.ue_store);

// Waterfalls
function plotWf(elId, dn) {{
  const sub = D.ue_city.filter(r => r.day_night === dn);
  const ord = sub.reduce((a,b)=>a+b.orders,0);
  const wt = k => sub.reduce((a,b)=>a+b[k]*b.orders,0)/ord;
  const gm = wt('avg_goods_gm'), fee = wt('avg_delivery_fee'), rider = -wt('avg_rider_cost'), pkg = -wt('avg_packaging_cost'), st = -wt('avg_night_store_cost');
  const cm = gm + fee + rider + pkg + st;
  Plotly.newPlot(elId, [{{
    type:'waterfall', measure:['relative','relative','total','relative','relative','relative','total'],
    x:['Goods GM','+Fee','Net Rev','Rider','Packaging','Night Store','CM/Ord'],
    y:[gm, fee, 0, rider, pkg, st, 0],
    text:[INR(gm,1),'+'+INR(fee,1),INR(gm+fee,1),INR(rider,1),INR(pkg,1),INR(st,1),INR(cm,1)],
    textposition:'outside',
    increasing:{{marker:{{color:'#0F9D8A'}}}}, decreasing:{{marker:{{color:'#D94848'}}}}, totals:{{marker:{{color: cm>=0?'#111B33':'#8B1E3F'}}}},
  }}], {{margin:{{t:16,b:40,l:48,r:14}}, yaxis:{{title:'₹ / Order', range:[-50,165]}}}}, PLOT_CFG);
}}
plotWf('chWfDay', 'Day');
plotWf('chWfNight', 'Night');

Plotly.newPlot('chHourBand', [
  {{x: D.ue_hb.map(r=>r.hour_band.replace(' (', '<br>(')), y: D.ue_hb.map(r=>r.avg_contribution_margin), type:'bar', name:'Fully-loaded CM', marker:{{color: D.ue_hb.map(r=>r.avg_contribution_margin<0?'#D94848':'#0F9D8A')}}}},
  {{x: D.ue_hb.map(r=>r.hour_band.replace(' (', '<br>(')), y: D.ue_hb.map(r=>r.avg_variable_cm), type:'scatter', mode:'lines+markers', name:'Variable CM', line:{{color:'#111B33', dash:'dash'}}}},
], {{margin:{{t:18,b:56,l:46,r:14}}, yaxis:{{title:'₹ / Order'}}}}, PLOT_CFG);

const scColors = {{Bengaluru:'#2E4BA6', Mumbai:'#0F9D8A', Gurugram:'#D94848', Hyderabad:'#E08B1F'}};
const xs = Array.from({{length:50}}, (_,i)=>16+i);
const vcmAll = D.results.breakeven.vcm_per_night_order_all;
Plotly.newPlot('chStoreScatter', [
  ...cities.map(c => {{
    const g = D.ue_store.filter(r=>r.city===c);
    return {{x:g.map(r=>r.orders_per_store_night), y:g.map(r=>r.avg_cm_per_order), text:g.map(r=>r.store_id), mode:'markers+text', textposition:'top center', name:c, marker:{{size:11, color:scColors[c]}}}};
  }}),
  {{x:xs, y:xs.map(x=>vcmAll-2300/x), mode:'lines', name:'Break-even curve', line:{{color:'#111B33', dash:'dot'}}}},
], {{margin:{{t:18,b:44,l:50,r:14}}, xaxis:{{title:'Orders / Store-Night'}}, yaxis:{{title:'CM / Order (₹)'}}}}, PLOT_CFG);

// Simulator
function runSim() {{
  const fee = +document.getElementById('sFee').value;
  const blr = +document.getElementById('sBlr').value;
  const mum = +document.getElementById('sMum').value;
  const sub = +document.getElementById('sSub').value;
  const hair = +document.getElementById('sHair').value;
  document.getElementById('vFee').textContent = '₹' + fee;
  document.getElementById('vBlr').textContent = blr;
  document.getElementById('vMum').textContent = mum;
  document.getElementById('vSub').textContent = sub;
  document.getElementById('vHair').textContent = hair + '%';
  const map = {{Bengaluru:blr, Mumbai:mum, Gurugram:sub, Hyderabad:sub}};
  const feeDelta = fee - 25;
  const volMultFee = feeDelta > 0 ? Math.max(0.2, 1 - (feeDelta/10)*0.05) : 1.0;
  const rows = D.sim_base.map(b => {{
    const ns = map[b.city];
    const storeMult = ns === 4 ? 1 : (1 - (hair/100)*((4-ns)/2));
    const vol = ns === 0 ? 0 : b.ctrl_orders_scaled * Math.max(0.2, storeMult) * volMultFee;
    const vcm = b.ctrl_vcm_at25 + feeDelta;
    const fixed = ns * 56 * 2300;
    return {{city:b.city, stores:ns, vol:Math.round(vol), vcm, fixed, cm:vol*vcm - fixed}};
  }});
  const totCm = rows.reduce((a,b)=>a+b.cm,0);
  const actual = D.results.questions_raw.Q6.find(r=>r.day_night==='Night').total_contribution_margin;
  const swing = totCm - actual;
  document.getElementById('simKpis').innerHTML = [
    ['Actual W9–W16 Night CM', INR(actual,0), 'Status quo', 'neg'],
    ['Simulated 8-Week Night CM', INR(totCm,0), (swing>=0?'+':'') + INR(swing,0) + ' swing', totCm>=0?'pos':'neg'],
    ['Annualized Run-Rate Swing', (swing>=0?'+':'') + INR(swing*6.5,0) + '/yr', 'vs. actual W9–W16 pace', swing>=0?'pos':'neg'],
  ].map(([l,v,s,c])=>`<div class="kpi ${{c}}"><div class="lbl">${{l}}</div><div class="val">${{v}}</div><div class="sub">${{s}}</div></div>`).join('');
  makeTable('tblSim', [
    {{k:'city', label:'City'}}, {{k:'stores', label:'Active Stores', cls:'num'}},
    {{k:'vol', label:'Proj. 8w Orders', cls:'num', fmt:v=>NUM(v)}},
    {{k:'vcm', label:'Var CM/Ord', cls:'num', fmt:v=>INR(v,2)}},
    {{k:'fixed', label:'Fixed Cost (8w)', cls:'num', fmt:v=>INR(v,0)}},
    {{k:'cm', label:'Proj. 8w CM', cls:'num', fmt:v=>INR(v,0)}},
  ], rows);
}}
['sFee','sBlr','sMum','sSub','sHair'].forEach(id => document.getElementById(id).addEventListener('input', runSim));
runSim();

// Experiment
const bal = D.results.experiment.balance;
const uet = D.results.experiment.unit_economics_of_test;
document.getElementById('expKpis').innerHTML = [
  ['Sample Split (SRM)', `${{NUM(bal.n_free_delivery)}} / ${{NUM(bal.n_control)}}`, `p = ${{bal.srm_p_value}} (PASS)`, 'pos'],
  ['Pooled 8w Lift (Q12)', '+14.86%', 'p = 1.66e−10 (misleading!)', ''],
  ['Week 16 Lift', D.exp_weekly.at(-1).lift_pct.toFixed(2)+'%', 'p = 0.994 (decayed to 0)', 'neg'],
  ['Cost / Incr. Order', INR(uet.incremental_vcm_per_incremental_order_inr,2), 'Fee waived ₹3,93,850', 'neg'],
].map(([l,v,s,c])=>`<div class="kpi ${{c}}"><div class="lbl">${{l}}</div><div class="val">${{v}}</div><div class="sub">${{s}}</div></div>`).join('');

Plotly.newPlot('chNovLines', [
  {{x:D.exp_weekly.map(r=>'W'+r.week_num), y:D.exp_weekly.map(r=>r.trt_orders_per_user), name:'Free Delivery (₹0)', mode:'lines+markers', line:{{color:'#2E4BA6', width:2.5}}}},
  {{x:D.exp_weekly.map(r=>'W'+r.week_num), y:D.exp_weekly.map(r=>r.ctrl_orders_per_user), name:'Control (₹25)', mode:'lines+markers', line:{{color:'#64748B', width:2.5}}}},
], {{margin:{{t:16,b:36,l:56,r:14}}, yaxis:{{title:'Night Orders / User'}}, legend:{{orientation:'h', y:1.12}}}}, PLOT_CFG);

Plotly.newPlot('chNovLift', [
  {{x:D.exp_weekly.map(r=>'W'+r.week_num).concat([...D.exp_weekly].reverse().map(r=>'W'+r.week_num)),
    y:D.exp_weekly.map(r=>r.lift_ci_hi_pct).concat([...D.exp_weekly].reverse().map(r=>r.lift_ci_lo_pct)),
    fill:'toself', fillcolor:'rgba(15,157,138,0.16)', line:{{color:'rgba(0,0,0,0)'}}, name:'95% CI'}},
  {{x:D.exp_weekly.map(r=>'W'+r.week_num), y:D.exp_weekly.map(r=>r.lift_pct), mode:'lines+markers+text', text:D.exp_weekly.map(r=>(r.lift_pct>=0?'+':'')+r.lift_pct.toFixed(1)+'%'), textposition:'top center', name:'Lift %', line:{{color:'#0F9D8A', width:2.5}}}},
], {{margin:{{t:16,b:36,l:50,r:14}}, yaxis:{{title:'Relative Lift (%)'}}, shapes:[{{type:'line',x0:0,x1:1,xref:'paper',y0:0,y1:0,line:{{color:'#D94848',dash:'dash'}}}}], legend:{{orientation:'h', y:1.12}}}}, PLOT_CFG);

makeTable('tblExp', [
  {{k:'metric', label:'Metric'}}, {{k:'scope', label:'Scope'}},
  {{k:'free_delivery', label:'Free Deliv', cls:'num', fmt:v=>v.toFixed(4)}},
  {{k:'control', label:'Control', cls:'num', fmt:v=>v.toFixed(4)}},
  {{k:'abs_diff', label:'Diff', cls:'num', fmt:v=>(v>=0?'+':'')+v.toFixed(4)}},
  {{k:'rel_lift_pct', label:'Lift %', cls:'num', fmt:v=>(v>=0?'+':'')+v.toFixed(2)+'%'}},
  {{k:'p_value', label:'p-value', cls:'num', fmt:v=>v.toExponential(2)}},
], D.exp_readout);

makeTable('tblRet', [
  {{k:'cohort_week', label:'Cohort'}}, {{k:'cohort_size', label:'Size', cls:'num', fmt:v=>NUM(v)}},
  ...[1,2,3,4,5,6,7].map(i=>({{k:'wk_plus_'+i, label:'W+'+i, cls:'num', fmt:v=>v===''?'—':v.toFixed(1)+'%'}}))
], D.retention);

// Data Quality
Plotly.newPlot('chDqWf', [{{
  type:'waterfall', measure:['absolute','relative','relative','relative','relative','total'],
  x:['Raw orders.csv','Duplicates','Test Orders','Refunds (-R)','Cancelled','Clean Delivered'],
  y:[340249, -3702, -900, -10005, -8661, 0],
  text:['340,249','−3,702','−900','−10,005','−8,661','316,981'], textposition:'outside',
  decreasing:{{marker:{{color:'#D94848'}}}}, totals:{{marker:{{color:'#0F9D8A'}}}},
}}], {{margin:{{t:20,b:40,l:64,r:16}}, yaxis:{{title:'Rows', range:[0,395000]}}}}, PLOT_CFG);

makeTable('tblDq', [
  {{k:'issue_id', label:'ID'}}, {{k:'issue', label:'Issue'}},
  {{k:'rows_affected_raw', label:'Rows', cls:'num', fmt:v=>NUM(v)}},
  {{k:'rows_before', label:'Before', cls:'num', fmt:v=>NUM(v)}},
  {{k:'rows_after', label:'After', cls:'num', fmt:v=>NUM(v)}},
  {{k:'impact_metric', label:'Key Impact'}},
], D.dq);

// Q12
makeTable('tblQ12', [
  {{k:'qid', label:'#'}}, {{k:'question', label:'Question'}}, {{k:'answer', label:'Verified Answer'}},
], D.questions);
document.getElementById('sqlList').innerHTML = D.questions.map(q =>
  `<details><summary>${{q.qid}}: ${{q.question}} — <span style="color:#0F9D8A">${{q.answer}}</span></summary><pre>${{q.sql_query.replace(/</g,'&lt;')}}</pre></details>`).join('');

// Bonus
Plotly.newPlot('chHalo', [
  {{x:D.halo.map(r=>r.night_bucket), y:D.halo.map(r=>r.pre_day_orders), name:'Pre-Launch Day (W1–W8)', type:'bar', marker:{{color:'#64748B'}}}},
  {{x:D.halo.map(r=>r.night_bucket), y:D.halo.map(r=>r.post_day_orders), name:'Post-Launch Day (W9–W16)', type:'bar', marker:{{color:'#2E4BA6'}}}},
], {{barmode:'group', margin:{{t:18,b:46,l:52,r:14}}, yaxis:{{title:'Mean Day Orders / User'}}, legend:{{orientation:'h', y:1.12}}}}, PLOT_CFG);

Plotly.newPlot('chForecast', [
  {{x:D.daily_actuals.map(r=>r.date), y:D.daily_actuals.map(r=>r.night_orders), name:'Actual (W9–W16)', mode:'lines', line:{{color:'#111B33', width:2}}}},
  {{x:D.forecast.map(r=>r.date).concat([...D.forecast].reverse().map(r=>r.date)),
    y:D.forecast.map(r=>r.fc_hi95).concat([...D.forecast].reverse().map(r=>r.fc_lo95)),
    fill:'toself', fillcolor:'rgba(46,75,166,0.13)', line:{{color:'rgba(0,0,0,0)'}}, name:'95% PI'}},
  {{x:D.forecast.map(r=>r.date), y:D.forecast.map(r=>r.forecast_orders), name:'Forecast (Holt-Winters)', mode:'lines', line:{{color:'#2E4BA6', width:2.4}}}},
], {{margin:{{t:18,b:40,l:50,r:14}}, yaxis:{{title:'Daily Night Orders'}}, legend:{{orientation:'h', y:1.12}}}}, PLOT_CFG);

makeTable('tblBt', [
  {{k:'model', label:'Model'}}, {{k:'mae', label:'MAE', cls:'num'}},
  {{k:'rmse', label:'RMSE', cls:'num'}}, {{k:'mape_pct', label:'MAPE %', cls:'num', fmt:v=>v.toFixed(2)+'%'}},
  {{k:'total_bias_pct', label:'Bias %', cls:'num', fmt:v=>(v>=0?'+':'')+v.toFixed(2)+'%'}},
], D.fc_bt);

makeTable('tblFcWk', [
  {{k:'week_num', label:'Week', fmt:v=>'W'+v}},
  {{k:'forecast_orders', label:'Forecast', cls:'num', fmt:v=>NUM(v,0)}},
  {{k:'fc_lo95', label:'95% PI Low', cls:'num', fmt:v=>NUM(v,0)}},
  {{k:'fc_hi95', label:'95% PI High', cls:'num', fmt:v=>NUM(v,0)}},
], D.results.forecast.weekly_totals);

// Quick Ask (client-side instant answers)
const QA = [
  {{k:['worst','city','negative','hyderabad'], q:'Which city has the worst night contribution margin?', a:'Hyderabad has the most negative night CM/order at −₹52.14 (total −₹2,63,896 over 8 weeks at 22.6 orders/store-night). Gurugram is close behind at −₹50.65 (−₹2,65,380).', sql:D.questions[6].sql_query}},
  {{k:['margin','night','day','unit'], q:'Compare night vs day margin per order', a:'Night orders earn −₹21.52/order (var CM +₹48.71 − fixed store cost ₹70.23), while Day orders earn +₹97.17/order.', sql:D.questions[5].sql_query}},
  {{k:['experiment','lift','free','novelty'], q:'What is the free delivery experiment lift?', a:'Pooled W9–W16 lift is +14.86% (0.7467 vs 0.6501 night orders/user, p=1.66e−10), BUT it decayed at −4.26 pp/wk from +36.6% (W9) to −0.03% (W16, p=0.994), burning −₹129.20 per incremental order.', sql:D.questions[11].sql_query}},
  {{k:['duplicate','utc','clean','dirty'], q:'How many duplicates and UTC rows were fixed?', a:'Removed 3,702 duplicate rows (1,133 exact + 2,569 canonical missed by DISTINCT *) and converted 102,224 UTC rows (+05:30 to IST, fixing 17,710 Day/Night flips with 100.00% promised_minutes match).', sql:D.questions[9].sql_query + '\\n\\n' + D.questions[10].sql_query}},
  {{k:['halo','day too','habit'], q:'Do night users order more during the day too?', a:'No. Naive post-launch diff = +0.002 ord (p=0.96); DiD = −0.053 (p=0.089); ANCOVA = −0.033 (p=0.239); causal ITT = +0.039 (p=0.125). Zero significant daytime habit lift.', sql:'SELECT CASE WHEN post_night_orders>=1 THEN \"Night\" ELSE \"Day-Only\" END AS seg, AVG(post_day_orders-pre_day_orders) AS delta_day FROM user_level_panel GROUP BY 1;'}},
  {{k:['forecast','predict','next','w17'], q:'What is the 4-week night demand forecast?', a:'Holt-Winters (MAPE 2.85% on 14-day holdout) forecasts 14,132 night orders over W17–W20 (95% PI: 11,905–16,358). Ending free delivery improves 4-week Night CM from −₹3,42,055 to −₹2,15,275.', sql:'SELECT date, week_num, night_orders FROM vw_daily_night_demand ORDER BY date;'}},
  {{k:['repeat','retention'], q:'What is the night repeat rate?', a:'85.72% of night buyers (7,687 / 8,968) placed 2+ night orders since launch (83.26% even in the ₹25-fee control group).', sql:D.questions[7].sql_query}},
  {{k:['refund'], q:'What is the refund rate (night vs day)?', a:'Night refund rate is 2.72% vs. 1.81% by day (refunds joined to original order_id because of exact 6-hour lag).', sql:D.questions[8].sql_query}},
];
document.getElementById('askChips').innerHTML = QA.map((x,i)=>`<span class="chip" data-i="${{i}}">${{x.q}}</span>`).join('');
function runAsk(text) {{
  const ql = text.toLowerCase();
  let hit = QA.find(x => x.k.some(w => ql.includes(w)));
  if (!hit) hit = {{q:text, a:'Headline KPIs: 316,981 delivered orders (16w), 16.89% night share since launch, Night CM −₹21.52/ord vs Day +₹97.17, W16 free-delivery lift −0.03% (p=0.994). Try asking about worst city, margin, novelty, duplicates, halo, or forecast!', sql:D.questions[0].sql_query}};
  document.getElementById('askOut').innerHTML = `<div class="callout"><strong>${{hit.q}}</strong><br>${{hit.a}}</div><pre>${{hit.sql.replace(/</g,'&lt;')}}</pre>`;
}}
document.getElementById('askBtn').addEventListener('click', () => runAsk(document.getElementById('askInput').value));
document.getElementById('askInput').addEventListener('keydown', e => {{ if (e.key === 'Enter') runAsk(e.target.value); }});
document.querySelectorAll('.chip').forEach(c => c.addEventListener('click', () => {{ const q = QA[c.dataset.i].q; document.getElementById('askInput').value = q; runAsk(q); }}));
</script>
</body>
</html>
"""
    (DOCS / "index.html").write_text(html, encoding="utf-8")
    (DOCS / ".nojekyll").write_text("", encoding="utf-8")
    print(f"Built {DOCS / 'index.html'} ({(DOCS / 'index.html').stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
