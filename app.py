"""Zippto Night Owl v1.1 — Interactive Executive Dashboard (Streamlit).

Reads exclusively from processed artifacts built strictly from the original
9 files inside zippto_night_owl_v1.1.zip.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parent
PROC = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"
sys.path.insert(0, str(ROOT / "src"))

from nl_to_sql import EXAMPLE_QUESTIONS, answer_question  # noqa: E402

st.set_page_config(
    page_title="Zippto Night Owl — CFO Analytics Dashboard",
    page_icon="🌙",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Executive CSS polish
st.markdown(
    """
    <style>
    .block-container { padding-top: 1.4rem; padding-bottom: 2rem; }
    .hero-banner {
        background: linear-gradient(120deg, #111B33 0%, #1E3369 62%, #2E4BA6 100%);
        color: #FFFFFF; padding: 1.2rem 1.6rem; border-radius: 14px;
        margin-bottom: 1rem; box-shadow: 0 4px 14px rgba(17,27,51,0.14);
    }
    .hero-banner h1 { margin: 0; font-size: 1.65rem; color: #FFFFFF; font-weight: 700; }
    .hero-banner p { margin: 0.3rem 0 0 0; font-size: 0.94rem; color: #D7E2FA; }
    .verdict-pill {
        display: inline-block; background: #0F9D8A; color: #FFFFFF;
        padding: 0.18rem 0.65rem; border-radius: 999px; font-size: 0.78rem;
        font-weight: 700; letter-spacing: 0.03em; margin-bottom: 0.35rem;
    }
    div[data-testid="stMetric"] {
        background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 10px;
        padding: 0.7rem 0.9rem; box-shadow: 0 1px 3px rgba(15,23,42,0.04);
    }
    </style>
    """,
    unsafe_allow_html=True,
)

NAVY = "#111B33"
INDIGO = "#2E4BA6"
TEAL = "#0F9D8A"
CORAL = "#D94848"
AMBER = "#E08B1F"
SLATE = "#64748B"

HOUR_BAND_ORDER = [
    "00:00-03:59 (Night)",
    "04:00-05:59 (Early AM)",
    "06:00-11:59 (Morning)",
    "12:00-17:59 (Afternoon)",
    "18:00-21:59 (Evening Peak)",
    "22:00-23:59 (Late Evening)",
]
CITY_ORDER = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]


@st.cache_data
def load_all_data():
    orders = pd.read_parquet(PROC / "orders_clean.parquet")
    store_nights = pd.read_parquet(PROC / "store_nights.parquet")
    users = pd.read_parquet(PROC / "user_level_panel.parquet")
    results = json.loads((PROC / "results_summary.json").read_text(encoding="utf-8"))
    dq = pd.read_csv(PROC / "data_quality_log.csv")
    q_df = pd.read_csv(PROC / "q1_to_q12_answers.csv")
    ue_city = pd.read_csv(PROC / "unit_economics_city.csv")
    ue_hb = pd.read_csv(PROC / "unit_economics_hour_band.csv")
    ue_store = pd.read_csv(PROC / "unit_economics_store.csv")
    exp_readout = pd.read_csv(PROC / "experiment_readout.csv")
    exp_weekly = pd.read_csv(PROC / "experiment_weekly.csv")
    exp_city = pd.read_csv(PROC / "experiment_city.csv")
    retention = pd.read_csv(PROC / "night_cohort_retention.csv")
    halo = pd.read_csv(PROC / "halo_analysis.csv")
    daily_actuals = pd.read_csv(PROC / "daily_night_actuals.csv")
    forecast = pd.read_csv(PROC / "night_forecast_4w.csv")
    fc_bt = pd.read_csv(PROC / "forecast_backtest.csv")
    return {
        "orders": orders,
        "store_nights": store_nights,
        "users": users,
        "results": results,
        "dq": dq,
        "q_df": q_df,
        "ue_city": ue_city,
        "ue_hb": ue_hb,
        "ue_store": ue_store,
        "exp_readout": exp_readout,
        "exp_weekly": exp_weekly,
        "exp_city": exp_city,
        "retention": retention,
        "halo": halo,
        "daily_actuals": daily_actuals,
        "forecast": forecast,
        "fc_bt": fc_bt,
    }


data = load_all_data()
orders_all = data["orders"]
sn_all = data["store_nights"]
results = data["results"]

# -----------------------------------------------------------------------------
# Sidebar Filters (M5)
# -----------------------------------------------------------------------------
st.sidebar.markdown("### 🌙 Filters")
period_choice = st.sidebar.radio(
    "Period",
    ["Since Launch (W9–W16)", "All 16 Weeks (W1–W16)", "Pre-Launch (W1–W8)"],
    index=0,
)
sel_cities = st.sidebar.multiselect("City", CITY_ORDER, default=CITY_ORDER)
sel_bands = st.sidebar.multiselect("Hour Band (IST)", HOUR_BAND_ORDER, default=HOUR_BAND_ORDER)
sel_exp = st.sidebar.multiselect(
    "Experiment Group",
    ["free_delivery", "control"],
    default=["free_delivery", "control"],
    format_func=lambda g: "Free Delivery (₹0 night)" if g == "free_delivery" else "Control (₹25 night)",
)

if period_choice == "Since Launch (W9–W16)":
    wk_min, wk_max = 9, 16
elif period_choice == "Pre-Launch (W1–W8)":
    wk_min, wk_max = 1, 8
else:
    wk_min, wk_max = 1, 16
sel_weeks = st.sidebar.slider("Week Range", min_value=wk_min, max_value=wk_max, value=(wk_min, wk_max))

st.sidebar.markdown("---")
st.sidebar.caption(
    "**Definitions (per `questions.md`)**\n"
    "- Night = 00:00–03:59 IST\n"
    "- Launch = 28 Sep 2026 (W9)\n"
    "- Cleaned delivered orders only\n"
    "- Net Rev = 22%×(GMV−Disc)+Fee\n"
    "- Fixed night store = ₹2,300/night"
)

# Apply filters
f_df = orders_all[
    orders_all["city"].isin(sel_cities)
    & orders_all["hour_band"].isin(sel_bands)
    & orders_all["experiment_group"].isin(sel_exp)
    & (orders_all["week_num"] >= sel_weeks[0])
    & (orders_all["week_num"] <= sel_weeks[1])
].copy()

# Compute exact fixed night store cost matching filtered City x Week when Night band is included
night_included = "00:00-03:59 (Night)" in sel_bands
single_arm = len(sel_exp) == 1
if night_included and sel_weeks[1] >= 9:
    sn_f = sn_all[
        sn_all["city"].isin(sel_cities)
        & (sn_all["week_num"] >= max(9, sel_weeks[0]))
        & (sn_all["week_num"] <= sel_weeks[1])
    ]
    exact_fixed_cost = float(sn_f["fixed_night_store_cost"].sum())
    alloc_fixed_cost = float(f_df["night_store_cost_alloc"].sum())
    # When filtering both experiment arms, exact == alloc (handles 0-order store-nights too!)
    used_fixed_cost = alloc_fixed_cost if single_arm else exact_fixed_cost
else:
    used_fixed_cost = 0.0

# Hero header
st.markdown(
    """
    <div class="hero-banner">
      <div class="verdict-pill">DATA VERDICT · SETTLED</div>
      <h1>Zippto Night Owl (00:00–04:00 IST) — Executive Decision Dashboard</h1>
      <p>316,981 cleaned delivered orders across 16 weeks (3 Aug – 22 Nov 2026) · 42,000 randomized users · 4 cities · 16 night-enabled dark stores</p>
    </div>
    """,
    unsafe_allow_html=True,
)

# Dynamic KPI strip
if len(f_df) == 0:
    st.warning("No orders match the current filter selection. Please widen your filters.")
    st.stop()

n_orders = len(f_df)
gross_gmv = float(f_df["gmv"].sum())
refund_gmv = float(f_df["refund_gmv"].sum())
net_gmv = gross_gmv - refund_gmv
aov = gross_gmv / n_orders
total_cm = float(f_df["variable_cm"].sum()) - used_fixed_cost
cm_per_order = total_cm / n_orders
cust_cnts = f_df.groupby("customer_id").size()
repeat_rate = 100.0 * float((cust_cnts >= 2).mean())
on_time_pct = 100.0 * float(f_df["is_on_time"].mean())
refund_rate = 100.0 * refund_gmv / gross_gmv

k1, k2, k3, k4, k5, k6, k7 = st.columns(7)
k1.metric("Delivered Orders", f"{n_orders:,}")
k2.metric("Net GMV", f"₹{net_gmv / 1e7:.2f} Cr", f"Gross ₹{gross_gmv / 1e7:.2f} Cr")
k3.metric("AOV (GMV)", f"₹{aov:,.2f}")
k4.metric("Margin / Order", f"₹{cm_per_order:,.2f}", f"Total ₹{total_cm / 1e5:,.1f}L")
k5.metric("Repeat Rate (2+)", f"{repeat_rate:.1f}%", f"{len(cust_cnts):,} users")
k6.metric("On-Time SLA", f"{on_time_pct:.1f}%")
k7.metric("Refund Rate", f"{refund_rate:.2f}%")

if single_arm and night_included:
    st.caption(
        "ℹ️ Single experiment arm selected: fixed night store cost (₹2,300/store-night) is pro-rated by order share "
        "in that arm. Compare **variable CM** for causal A/B profit impact."
    )

# Tabs
tabs = st.tabs([
    "📊 Overview & Drill-Down",
    "💰 Unit Economics & Simulator",
    "🧪 Experiment Readout",
    "🧹 Data Quality Audit",
    "❓ 12 Questions & SQL",
    "📄 CFO Memo (1-Page)",
    "🚀 Bonus: Halo & Forecast",
    "💬 Ask the Data",
])

# =============================================================================
# TAB 1: Overview & Drill-Down
# =============================================================================
with tabs[0]:
    c_left, c_right = st.columns([1.35, 1.0])
    with c_left:
        wk_grp = f_df.groupby(["week_num", "day_night"], as_index=False).agg(
            orders=("order_id", "count"),
            gmv=("gmv", "sum"),
            cm=("contribution_margin", "sum"),
            on_time=("is_on_time", lambda s: 100.0 * s.mean()),
        )
        fig_wk = px.bar(
            wk_grp,
            x="week_num",
            y="orders",
            color="day_night",
            color_discrete_map={"Day": TEAL, "Night": INDIGO},
            title="Weekly Delivered Orders (Day vs Night)",
            labels={"week_num": "Week Number", "orders": "Delivered Orders", "day_night": "Window"},
        )
        fig_wk.update_layout(height=360, margin=dict(t=45, b=35, l=45, r=15), barmode="stack")
        if wk_min <= 8 and wk_max >= 9:
            fig_wk.add_vline(x=8.5, line_dash="dash", line_color=CORAL, annotation_text="Night Launch (W9)")
        st.plotly_chart(fig_wk)

    with c_right:
        city_grp = f_df.groupby(["city", "day_night"], as_index=False).agg(
            orders=("order_id", "count"),
            net_gmv=("net_gmv", "sum"),
            aov=("gmv", "mean"),
            cm_order=("contribution_margin", "mean"),
            on_time=("is_on_time", lambda s: 100.0 * s.mean()),
        )
        fig_ct = px.bar(
            city_grp,
            x="city",
            y="cm_order",
            color="day_night",
            barmode="group",
            color_discrete_map={"Day": TEAL, "Night": CORAL},
            category_orders={"city": CITY_ORDER},
            title="Margin per Order by City (Day vs Night)",
            labels={"cm_order": "CM / Order (₹)", "city": "City", "day_night": "Window"},
            text_auto=".1f",
        )
        fig_ct.add_hline(y=0, line_color=NAVY, line_width=1)
        fig_ct.update_layout(height=360, margin=dict(t=45, b=35, l=45, r=15))
        st.plotly_chart(fig_ct)

    # Interactive City -> Store Drill-down
    st.markdown("#### 🔎 City → Store Drill-Down")
    dd_city = st.selectbox("Select City to drill down by dark store:", ["All Cities"] + sel_cities, index=0)
    dd_df = f_df if dd_city == "All Cities" else f_df[f_df["city"] == dd_city]
    store_tbl = (
        dd_df.groupby(["store_id", "city", "night_enabled"], as_index=False)
        .agg(
            orders=("order_id", "count"),
            night_orders=("is_night", "sum"),
            net_gmv=("net_gmv", "sum"),
            aov=("gmv", "mean"),
            avg_var_cm=("variable_cm", "mean"),
            avg_cm=("contribution_margin", "mean"),
            total_cm=("contribution_margin", "sum"),
            on_time_pct=("is_on_time", lambda s: 100.0 * s.mean()),
            refund_rate_pct=("refund_gmv", lambda s: 0.0),
        )
    )
    ref_s = dd_df.groupby("store_id").apply(lambda d: 100.0 * d["refund_gmv"].sum() / d["gmv"].sum(), include_groups=False)
    store_tbl["refund_rate_pct"] = store_tbl["store_id"].map(ref_s).round(2)
    store_tbl["night_enabled"] = store_tbl["night_enabled"].map({1: "Yes", 0: "No"})
    st.dataframe(
        store_tbl.sort_values("avg_cm").style.format({
            "orders": "{:,}",
            "night_orders": "{:,}",
            "net_gmv": "₹{:,.0f}",
            "aov": "₹{:,.2f}",
            "avg_var_cm": "₹{:,.2f}",
            "avg_cm": "₹{:,.2f}",
            "total_cm": "₹{:,.0f}",
            "on_time_pct": "{:.1f}%",
            "refund_rate_pct": "{:.2f}%",
        }),
        hide_index=True,
    )


# =============================================================================
# TAB 2: Unit Economics & CFO Simulator
# =============================================================================
with tabs[1]:
    st.markdown("#### Margin Build-Up Waterfall (Filtered Slice: Day vs Night)")
    wf_col1, wf_col2 = st.columns(2)
    for col_box, dn in [(wf_col1, "Day"), (wf_col2, "Night")]:
        sub = f_df[f_df["day_night"] == dn]
        with col_box:
            if len(sub) == 0:
                st.info(f"No {dn} orders in current filter slice.")
            else:
                goods_gm = float(sub["goods_gross_margin"].mean())
                fee = float(sub["delivery_fee"].mean())
                rider = -float(sub["rider_cost"].mean())
                pkg = -float(sub["packaging_cost"].mean())
                store_c = -float(sub["night_store_cost_alloc"].mean())
                cm_val = goods_gm + fee + rider + pkg + store_c
                fig_wf = go.Figure(go.Waterfall(
                    orientation="v",
                    measure=["relative", "relative", "total", "relative", "relative", "relative", "total"],
                    x=["Goods GM\n(22% net)", "Delivery\nFee", "Net\nRevenue", "Rider\nCost", "Packaging", "Night\nStore", "CM /\nOrder"],
                    y=[goods_gm, fee, 0, rider, pkg, store_c, 0],
                    text=[f"₹{goods_gm:.1f}", f"+₹{fee:.1f}", f"₹{goods_gm+fee:.1f}", f"₹{rider:.1f}", f"₹{pkg:.1f}", f"₹{store_c:.1f}", f"₹{cm_val:.1f}"],
                    textposition="outside",
                    increasing={"marker": {"color": TEAL}},
                    decreasing={"marker": {"color": CORAL}},
                    totals={"marker": {"color": NAVY if cm_val >= 0 else "#8B1E3F"}},
                ))
                fig_wf.update_layout(
                    title=f"{dn} Orders Bridge (n = {len(sub):,})",
                    height=370,
                    yaxis_title="₹ per Order",
                    margin=dict(t=45, b=35, l=45, r=15),
                )
                st.plotly_chart(fig_wf)

    hm_col, sc_col = st.columns([1.05, 1.15])
    with hm_col:
        piv = f_df.pivot_table(index="hour_band", columns="city", values="contribution_margin", aggfunc="mean")
        piv = piv.reindex([b for b in HOUR_BAND_ORDER if b in piv.index])
        fig_hm = px.imshow(
            piv,
            text_auto=".1f",
            color_continuous_scale="RdYlGn",
            color_continuous_midpoint=0,
            title="Avg Contribution Margin / Order (₹) — Hour Band × City",
            aspect="auto",
        )
        fig_hm.update_layout(height=360, margin=dict(t=45, b=35, l=20, r=15))
        st.plotly_chart(fig_hm)

    with sc_col:
        st_df = data["ue_store"]
        be_ord = results["breakeven"]["breakeven_orders_per_sn_current_mix"]
        fig_sc = px.scatter(
            st_df,
            x="orders_per_store_night",
            y="avg_cm_per_order",
            color="city",
            size="night_orders",
            hover_data=["store_id", "night_orders", "avg_variable_cm", "avg_store_cost_per_order", "total_cm", "on_time_pct"],
            title="All 16 Night-Enabled Stores: Utilization vs Margin/Order",
            labels={"orders_per_store_night": "Orders / Store-Night", "avg_cm_per_order": "CM / Order (₹)"},
            color_discrete_sequence=[INDIGO, TEAL, CORAL, AMBER],
        )
        xs = np.linspace(15, 65, 120)
        vcm_all = results["breakeven"]["vcm_per_night_order_all"]
        fig_sc.add_trace(go.Scatter(x=xs, y=vcm_all - 2300.0 / xs, mode="lines", name="Break-even Curve", line=dict(color=NAVY, dash="dash")))
        fig_sc.add_hline(y=0, line_color=CORAL, line_dash="dot")
        if be_ord:
            fig_sc.add_vline(x=be_ord, line_color=TEAL, line_dash="dot", annotation_text=f"BE ~{be_ord:.0f}")
        fig_sc.update_layout(height=360, margin=dict(t=45, b=35, l=45, r=15))
        st.plotly_chart(fig_sc)

    # Interactive What-If Simulator
    st.markdown("---")
    st.markdown("#### 🎛️ Interactive CFO Turnaround Simulator (8-Week Night Projection)")
    st.caption("Uses **control-group baseline** (zero free-delivery subsidy lift, ₹25 fee = ₹61.99 avg variable CM/order) so projections are strictly conservative.")
    s1, s2, s3, s4 = st.columns(4)
    sim_fee = s1.slider("Night Delivery Fee (₹)", 0, 50, 25, step=5)
    sim_blr = s2.slider("Bengaluru Night Stores", 0, 4, 4)
    sim_mum = s3.slider("Mumbai Night Stores", 0, 4, 4)
    sim_sub = s4.slider("GGN & HYD Stores (each)", 0, 4, 2)
    sim_haircut = st.slider("Demand retention haircut when pausing 2 stores in a city (%)", 0, 40, 20, step=5)
    sim_elasticity = st.slider("Extra demand change per +₹10 fee above ₹25 (%)", -15, 0, -5, step=1)

    pn_ctrl = orders_all[(orders_all["is_post_launch"] == 1) & (orders_all["is_night"] == 1) & (orders_all["experiment_group"] == "control")]
    scale_factor = 42000.0 / 20902.0
    sim_rows = []
    for city, n_stores in [("Bengaluru", sim_blr), ("Mumbai", sim_mum), ("Gurugram", sim_sub), ("Hyderabad", sim_sub)]:
        sub_c = pn_ctrl[pn_ctrl["city"] == city]
        base_vol = len(sub_c) * scale_factor
        base_vcm_at25 = float(sub_c["variable_cm"].mean())
        fee_delta = sim_fee - 25.0
        vol_mult_fee = max(0.2, 1.0 + (fee_delta / 10.0) * (abs(sim_elasticity) / 100.0 * (-1.0))) if fee_delta > 0 else 1.0
        if n_stores == 0:
            vol = 0.0
            fixed = 0.0
        else:
            store_mult = 1.0 if n_stores == 4 else (1.0 - (sim_haircut / 100.0) * ((4 - n_stores) / 2.0))
            vol = base_vol * max(0.2, store_mult) * vol_mult_fee
            fixed = n_stores * 56 * 2300.0
        new_vcm = base_vcm_at25 + fee_delta
        cm_8w = vol * new_vcm - fixed
        sim_rows.append({"City": city, "Active Stores": n_stores, "Proj. 8w Orders": round(vol), "Var CM/Ord (₹)": round(new_vcm, 2), "Fixed Cost (₹)": round(fixed), "Proj. 8w CM (₹)": round(cm_8w)})
    sim_df = pd.DataFrame(sim_rows)
    tot_sim_cm = sim_df["Proj. 8w CM (₹)"].sum()
    actual_cm = float(results["questions_raw"]["Q6"][0]["total_contribution_margin"])
    m1, m2, m3 = st.columns(3)
    m1.metric("Actual W9–W16 Night CM", f"₹{actual_cm:,.0f}")
    m2.metric("Simulated 8-Week Night CM", f"₹{tot_sim_cm:,.0f}", f"{tot_sim_cm - actual_cm:+,.0f} ₹ swing")
    m3.metric("Annualized Run-Rate Swing", f"₹{(tot_sim_cm - actual_cm) * 6.5:,.0f} / yr")
    st.dataframe(sim_df.style.format({"Proj. 8w Orders": "{:,.0f}", "Var CM/Ord (₹)": "₹{:,.2f}", "Fixed Cost (₹)": "₹{:,.0f}", "Proj. 8w CM (₹)": "₹{:,.0f}"}), hide_index=True)

    be = results["breakeven"]
    st.info(
        f"**Refund Accounting Sensitivity (Night CM/Order):** Base `cost_sheet.json` = **₹{be['refund_sensitivity_night_cm_base']:.2f}** · "
        f"22% margin clawback on refunded GMV = **₹{be['refund_sensitivity_night_cm_22pct_clawback']:.2f}** · "
        f"100% unrecovered refund loss = **₹{be['refund_sensitivity_night_cm_100pct_loss']:.2f}**."
    )


# =============================================================================
# TAB 3: Experiment Readout (M4)
# =============================================================================
with tabs[2]:
    bal = results["experiment"]["balance"]
    nov = results["experiment"]["novelty"]
    ue_test = results["experiment"]["unit_economics_of_test"]

    b1, b2, b3, b4 = st.columns(4)
    b1.metric("Sample Split (SRM Check)", f"{bal['n_free_delivery']:,} / {bal['n_control']:,}", f"p = {bal['srm_p_value']:.3f} (PASS)")
    b2.metric("Overall Night Lift (W9–W16)", "+14.86%", "p = 1.66e-10 (MISLEADING)")
    b3.metric("Week 16 Night Lift", f"{data['exp_weekly'].iloc[-1]['lift_pct']:+.2f}%", f"p = {data['exp_weekly'].iloc[-1]['p_value']:.3f} (GONE!)")
    b4.metric("Incr. Cost / Incr. Order", f"₹{ue_test['incremental_vcm_per_incremental_order_inr']:.2f}", f"Fee waived ₹{ue_test['fee_waived_total_inr']:,.0f}")

    st.warning(
        "**Key Causal Finding — 100% Novelty Decay:** Free night delivery looked like a massive win in Week 9 (**+36.6%**, p < 1e-16), "
        f"but decayed at **{nov['lift_slope_pct_per_week']:+.2f} pp/week (p = {nov['lift_slope_p_value']:.4f})** and hit **−0.03% (p = 0.994)** by Week 16! "
        "Meanwhile, it burned **₹263,248** in incremental night variable CM (**−₹12.48/user**, bootstrap 95% CI [−₹14.15, −₹10.83]) "
        "and lowered **total Day + Night variable CM by −₹7.47/user (p = 0.020)**."
    )

    nw1, nw2 = st.columns(2)
    wk_exp = data["exp_weekly"]
    with nw1:
        fig_n1 = go.Figure()
        fig_n1.add_trace(go.Scatter(x=wk_exp["week_num"], y=wk_exp["trt_orders_per_user"], mode="lines+markers", name="Free Delivery (₹0)", line=dict(color=INDIGO, width=2.5)))
        fig_n1.add_trace(go.Scatter(x=wk_exp["week_num"], y=wk_exp["ctrl_orders_per_user"], mode="lines+markers", name="Control (₹25)", line=dict(color=SLATE, width=2.5)))
        fig_n1.update_layout(title="Weekly Night Orders / Assigned User (W9–W16)", xaxis_title="Week", yaxis_title="Orders / User", height=340, margin=dict(t=45, b=35))
        st.plotly_chart(fig_n1)

    with nw2:
        fig_n2 = go.Figure()
        fig_n2.add_trace(go.Scatter(x=list(wk_exp["week_num"]) + list(wk_exp["week_num"][::-1]), y=list(wk_exp["lift_ci_hi_pct"]) + list(wk_exp["lift_ci_lo_pct"][::-1]), fill="toself", fillcolor="rgba(15,157,138,0.18)", line=dict(color="rgba(0,0,0,0)"), name="95% CI"))
        fig_n2.add_trace(go.Scatter(x=wk_exp["week_num"], y=wk_exp["lift_pct"], mode="lines+markers+text", text=[f"{v:+.1f}%" for v in wk_exp["lift_pct"]], textposition="top center", name="Weekly Lift %", line=dict(color=TEAL, width=2.5)))
        fig_n2.add_hline(y=0, line_color=CORAL, line_dash="dash")
        fig_n2.update_layout(title="Novelty Decay: Weekly Relative Lift % (95% CI)", xaxis_title="Week", yaxis_title="Lift (%)", height=340, margin=dict(t=45, b=35))
        st.plotly_chart(fig_n2)

    st.markdown("#### Full A/B Readout Table (Welch t-test / Two-Proportion z-test, 95% CIs)")
    st.dataframe(data["exp_readout"].style.format({"free_delivery": "{:,.4f}", "control": "{:,.4f}", "abs_diff": "{:+,.4f}", "ci_95_lo": "{:+,.4f}", "ci_95_hi": "{:+,.4f}", "rel_lift_pct": "{:+.2f}%", "p_value": "{:.2e}"}), hide_index=True)

    ec1, ec2 = st.columns([1.05, 1.0])
    with ec1:
        st.markdown("#### Pre-Launch Balance & SRM Checks (W1–W8)")
        bal_tbl = pd.DataFrame([
            {"Check": "Sample Ratio (Free / Total)", "Free Delivery": f"{bal['n_free_delivery']:,} ({bal['share_free_delivery_pct']:.2f}%)", "Control": f"{bal['n_control']:,}", "p-value": bal["srm_p_value"], "Status": "PASS"},
            {"Check": "City Mix (chi-square)", "Free Delivery": "4 cities", "Control": "4 cities", "p-value": bal["city_p_value"], "Status": "PASS"},
            {"Check": "Pre-Launch Day Orders / User", "Free Delivery": f"{bal['pre_day_orders_per_user']['t_mean']:.3f}", "Control": f"{bal['pre_day_orders_per_user']['c_mean']:.3f}", "p-value": round(bal["pre_day_orders_per_user"]["p_value"], 4), "Status": "PASS"},
            {"Check": "Pre-Launch Day GMV / User", "Free Delivery": f"₹{bal['pre_day_gmv_per_user']['t_mean']:,.1f}", "Control": f"₹{bal['pre_day_gmv_per_user']['c_mean']:,.1f}", "p-value": round(bal["pre_day_gmv_per_user"]["p_value"], 4), "Status": "PASS"},
            {"Check": "Pre-Launch Day Var CM / User", "Free Delivery": f"₹{bal['pre_day_vcm_per_user']['t_mean']:,.1f}", "Control": f"₹{bal['pre_day_vcm_per_user']['c_mean']:,.1f}", "p-value": round(bal["pre_day_vcm_per_user"]["p_value"], 4), "Status": "PASS"},
            {"Check": "Account Tenure at Launch (days)", "Free Delivery": f"{bal['tenure_days']['t_mean']:.1f}", "Control": f"{bal['tenure_days']['c_mean']:.1f}", "p-value": round(bal["tenure_days"]["p_value"], 4), "Status": "WATCH (-3.0d, 1.1%)"},
        ])
        st.dataframe(bal_tbl, hide_index=True)

    with ec2:
        st.markdown("#### Night Cohort Weekly Retention (W9–W12 Triers, %)")
        st.dataframe(data["retention"], hide_index=True)
        st.caption("Flat ~31–34% weekly retention from W+1 to W+7 proves the core night-owl segment is genuinely sticky — independent of the ₹0 fee waiver.")


# =============================================================================
# TAB 4: Data Quality Audit (M1)
# =============================================================================
with tabs[3]:
    st.markdown("#### M1 Data Quality Pipeline Reconciliation (Raw → Clean Delivered)")
    wf_img = REPORTS / "figures" / "01_data_quality_waterfall.png"
    if wf_img.exists():
        st.image(str(wf_img), width="stretch")
    st.dataframe(data["dq"], hide_index=True)
    st.success(
        "**External Proof of UTC→IST Fix:** After adding `+05:30` to all `102,224` `legacy_pos` ISO-Z rows, "
        "**100.00%** of post-launch UTC delivered orders align with `promised_minutes` (`8,964 / 8,964` night orders = 15 min, "
        "`43,973 / 43,973` day orders = 10 min). Without this fix, **17,710** rows flip between Day and Night!"
    )


# =============================================================================
# TAB 5: The 12 Business Questions & SQL (M3)
# =============================================================================
with tabs[4]:
    st.markdown("#### M3 Answer Table — All 12 Mandatory Questions & Verified SQLite SQL")
    q_df = data["q_df"]
    st.dataframe(q_df[["qid", "question", "answer"]], hide_index=True)
    st.download_button("⬇️ Download Q1–Q12 Answer Table (CSV)", q_df.to_csv(index=False).encode("utf-8"), "q1_to_q12_answers.csv", "text/csv")
    st.markdown("##### Inspect Exact SQL Queries")
    for _, row in q_df.iterrows():
        with st.expander(f"{row['qid']}: {row['question']}  —  **{row['answer']}**"):
            st.code(row["sql_query"], language="sql")


# =============================================================================
# TAB 6: CFO Memo (M6)
# =============================================================================
with tabs[5]:
    dl1, dl2 = st.columns(2)
    cfo_pdf = REPORTS / "CFO_Memo.pdf"
    full_pdf = REPORTS / "Full_Analysis_Report.pdf"
    if cfo_pdf.exists():
        dl1.download_button("📄 Download 1-Page CFO Memo (PDF)", cfo_pdf.read_bytes(), "Zippto_Night_Owl_CFO_Memo.pdf", "application/pdf")
    if full_pdf.exists():
        dl2.download_button("📘 Download Full Analysis Report (PDF)", full_pdf.read_bytes(), "Zippto_Night_Owl_Full_Report.pdf", "application/pdf")
    cfo_md = REPORTS / "CFO_Memo.md"
    if cfo_md.exists():
        st.markdown(cfo_md.read_text(encoding="utf-8"))
    else:
        st.info("Run `python src/generate_reports.py` to generate the CFO Memo.")


# =============================================================================
# TAB 7: Bonus — Daytime Halo & 4-Week Forecast
# =============================================================================
with tabs[6]:
    h = results["halo_analysis"]
    st.markdown("#### Bonus 1: Do Night Users Order More During the Day Too?")
    hc1, hc2, hc3, hc4 = st.columns(4)
    hc1.metric("Naive Post-Launch Diff", f"{h['naive_post_day_orders']['diff']:+.3f} ord", f"p = {h['naive_post_day_orders']['p_value']:.3f} (n.s.)")
    hc2.metric("Obs. DiD (Post−Pre)", f"{h['did_delta_day_orders']['diff']:+.3f} ord", f"p = {h['did_delta_day_orders']['p_value']:.3f} (n.s.)")
    hc3.metric("ANCOVA (City + Tenure)", f"{h['ancova_coef_is_night_user']:+.3f} ord", f"p = {h['ancova_p_value']:.3f} (n.s.)")
    hc4.metric("Causal ITT (Free Deliv)", f"{h['itt_delta_day_orders_coef']:+.3f} ord", f"p = {h['itt_delta_day_orders_p']:.3f} (n.s.)")

    st.info(
        "**Verdict:** Across every observational, Difference-in-Differences, ANCOVA, and randomized ITT test, "
        "there is **no statistically significant daytime habit/halo effect** from night ordering. Growth's claim that nights "
        "drive incremental daytime orders is **not supported by the data** — Night Owl must stand on its own unit economics."
    )
    halo_df = data["halo"]
    fig_h = go.Figure()
    fig_h.add_trace(go.Bar(x=halo_df["night_bucket"], y=halo_df["pre_day_orders"], name="Pre-Launch Day (W1–W8)", marker_color=SLATE))
    fig_h.add_trace(go.Bar(x=halo_df["night_bucket"], y=halo_df["post_day_orders"], name="Post-Launch Day (W9–W16)", marker_color=INDIGO))
    fig_h.update_layout(barmode="group", title="Daytime Orders per User by Night Usage Frequency", yaxis_title="Mean Day Orders / User", height=320, margin=dict(t=45, b=35))
    st.plotly_chart(fig_h)

    st.markdown("---")
    st.markdown("#### Bonus 2: 4-Week Night Demand Forecast (W17–W20: 23 Nov – 20 Dec 2026)")
    fc_s = results["forecast"]
    f1, f2, f3, f4 = st.columns(4)
    f1.metric("Best Model (Holdout W15–W16)", "Holt-Winters", f"MAPE {fc_s['backtest'][0]['mape_pct']:.2f}%")
    f2.metric("Forecast W17–W20 Orders", f"{fc_s['total_forecast_4w_w17_w20']:,.0f}", f"95% PI [{fc_s['ci_95_total_4w'][0]:,.0f}, {fc_s['ci_95_total_4w'][1]:,.0f}]")
    f3.metric("Status-Quo 4w Night CM", f"₹{fc_s['projected_cm_4w_status_quo']:,.0f}")
    f4.metric("End Free Delivery 4w CM", f"₹{fc_s['projected_cm_4w_end_free_delivery']:,.0f}", f"{fc_s['projected_cm_4w_end_free_delivery'] - fc_s['projected_cm_4w_status_quo']:+,.0f} ₹ better")

    da = data["daily_actuals"].copy()
    fc = data["forecast"].copy()
    da["date"] = pd.to_datetime(da["date"])
    fc["date"] = pd.to_datetime(fc["date"])
    fig_fc = go.Figure()
    fig_fc.add_trace(go.Scatter(x=da["date"], y=da["night_orders"], mode="lines", name="Actual (W9–W16)", line=dict(color=NAVY, width=2)))
    fig_fc.add_trace(go.Scatter(x=list(fc["date"]) + list(fc["date"][::-1]), y=list(fc["fc_hi95"]) + list(fc["fc_lo95"][::-1]), fill="toself", fillcolor="rgba(46,75,166,0.12)", line=dict(color="rgba(0,0,0,0)"), name="95% PI"))
    fig_fc.add_trace(go.Scatter(x=list(fc["date"]) + list(fc["date"][::-1]), y=list(fc["fc_hi80"]) + list(fc["fc_lo80"][::-1]), fill="toself", fillcolor="rgba(46,75,166,0.24)", line=dict(color="rgba(0,0,0,0)"), name="80% PI"))
    fig_fc.add_trace(go.Scatter(x=fc["date"], y=fc["forecast_orders"], mode="lines", name="Forecast (Holt-Winters)", line=dict(color=INDIGO, width=2.4)))
    fig_fc.update_layout(title="Daily Night Orders: Actuals + 28-Day Forecast with Prediction Intervals", yaxis_title="Daily Night Orders", height=360, margin=dict(t=45, b=35))
    st.plotly_chart(fig_fc)

    bt1, bt2 = st.columns(2)
    with bt1:
        st.markdown("##### Model Backtest (14-Day Holdout W15–W16)")
        st.dataframe(data["fc_bt"], hide_index=True)
    with bt2:
        st.markdown("##### Weekly Forecast Totals (W17–W20)")
        st.dataframe(pd.DataFrame(fc_s["weekly_totals"]), hide_index=True)


# =============================================================================
# TAB 8: Bonus 3 — Ask the Data Chat
# =============================================================================
with tabs[7]:
    st.markdown("#### 💬 Ask the Data — Live Read-Only SQL Analytics Chat")
    st.caption("Ask any question in plain English — or paste a read-only `SELECT` / `WITH` SQL query directly. Zero external API key required.")

    if "chat_history" not in st.session_state:
        st.session_state["chat_history"] = []

    st.markdown("**Quick starter questions:**")
    btn_cols = st.columns(3)
    clicked_prompt = None
    for idx, ex in enumerate(EXAMPLE_QUESTIONS[:9]):
        if btn_cols[idx % 3].button(ex, key=f"ex_btn_{idx}"):
            clicked_prompt = ex

    user_prompt = st.chat_input("Ask about city margins, experiment lift, novelty, stores, promos, refunds, forecast, or paste SQL...")
    prompt_to_run = clicked_prompt or user_prompt

    if prompt_to_run:
        ans = answer_question(prompt_to_run)
        st.session_state["chat_history"].append((prompt_to_run, ans))

    for idx, (pq, ans) in enumerate(reversed(st.session_state["chat_history"])):
        with st.chat_message("user"):
            st.markdown(pq)
        with st.chat_message("assistant"):
            st.markdown(f"**{ans.title}**")
            st.markdown(ans.summary)
            if ans.chart_type and not ans.df.empty and ans.chart_x in ans.df.columns and ans.chart_y in ans.df.columns:
                if ans.chart_type == "line":
                    fc_plot = px.line(ans.df, x=ans.chart_x, y=ans.chart_y, color=ans.chart_color, markers=True)
                else:
                    fc_plot = px.bar(ans.df, x=ans.chart_x, y=ans.chart_y, color=ans.chart_color)
                fc_plot.update_layout(height=280, margin=dict(t=20, b=30, l=40, r=15))
                st.plotly_chart(fc_plot, key=f"chat_chart_{idx}")
            if not ans.df.empty:
                st.dataframe(ans.df, hide_index=True)
            if ans.sql:
                with st.expander("View executed SQL"):
                    st.code(ans.sql, language="sql")
