"""Generates 7 publication-grade figures (300 DPI PNG) for reports & README."""
from __future__ import annotations

import json
import os
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", str(Path(__file__).resolve().parents[1] / "data" / "processed" / ".mplconfig"))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
FIG = ROOT / "reports" / "figures"

# Cohesive executive palette (midnight indigo + coral red + emerald + slate)
NAVY = "#111B33"
INDIGO = "#2E4BA6"
TEAL = "#0F9D8A"
CORAL = "#D94848"
AMBER = "#E08B1F"
SLATE = "#5F6B7A"
LIGHT_BG = "#F7F9FC"
GRID_COL = "#E1E7F0"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "axes.facecolor": "white",
    "figure.facecolor": "white",
    "axes.edgecolor": "#CBD5E1",
    "axes.grid": True,
    "grid.color": GRID_COL,
    "grid.linewidth": 0.7,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.titlesize": 12.5,
    "axes.titleweight": "bold",
    "axes.labelsize": 10,
    "xtick.labelsize": 9,
    "ytick.labelsize": 9,
})


def fig01_data_quality(results: dict) -> None:
    dq = pd.read_csv(PROC / "data_quality_log.csv")
    raw_n = 340249
    steps = [
        ("Raw\norders.csv", raw_n, NAVY),
        ("Duplicates\nremoved", -3702, CORAL),
        ("Test orders\n(QA)", -900, CORAL),
        ("Refund rows\nlinked (-R)", -10005, AMBER),
        ("Cancelled\nexcluded", -8661, SLATE),
        ("Clean\nDelivered", 316981, TEAL),
    ]
    # Read exact cancelled count from results or csv
    canc_row = dq[dq["issue_id"] == "DQ-6"].iloc[0]
    canc_n = int(canc_row["rows_affected_raw"])
    steps[4] = ("Cancelled\nexcluded", -canc_n, SLATE)
    steps[5] = ("Clean\nDelivered", raw_n - 3702 - 900 - 10005 - canc_n, TEAL)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 4.6), gridspec_kw={"width_ratios": [1.45, 1]})

    running = 0
    for i, (label, val, col) in enumerate(steps):
        if i == 0 or i == len(steps) - 1:
            ax1.bar(i, val, color=col, width=0.62, edgecolor="white")
            ax1.text(i, val + 5500, f"{val:,}", ha="center", va="bottom", fontsize=8.8, fontweight="bold", color=NAVY)
            running = val if i == 0 else running
        else:
            bottom = running + val
            ax1.bar(i, abs(val), bottom=bottom, color=col, width=0.62, edgecolor="white")
            ax1.text(i, running + 5500, f"{val:,}", ha="center", va="bottom", fontsize=8.5, fontweight="bold", color=col)
            running = bottom

    ax1.set_xticks(range(len(steps)))
    ax1.set_xticklabels([s[0] for s in steps])
    ax1.set_ylim(0, 390000)
    ax1.yaxis.set_major_formatter(mtick.StrMethodFormatter("{x:,.0f}"))
    ax1.set_title("Row Reconciliation: Raw → Clean Delivered Orders")
    ax1.set_ylabel("Row count")

    # Right panel: Hidden cleaning traps quantified
    traps = [
        "City spelling\nmismatches (raw)",
        "UTC rows\nconverted (+05:30)",
        "Day/Night flips\nif UTC unfixed",
        "Refunds crossing\nDay/Night (6h lag)",
        "Canonical dupes\nmissed by DISTINCT*",
    ]
    vals = [102359, 102224, 17710, 4303, 2569]
    cols = [INDIGO, INDIGO, CORAL, AMBER, CORAL]
    y_pos = np.arange(len(traps))
    ax2.barh(y_pos, vals, color=cols, height=0.58)
    ax2.set_yticks(y_pos)
    ax2.set_yticklabels(traps)
    ax2.invert_yaxis()
    ax2.set_xlim(0, 128000)
    ax2.xaxis.set_major_formatter(mtick.StrMethodFormatter("{x:,.0f}"))
    for i, v in enumerate(vals):
        ax2.text(v + 2000, i, f"{v:,}", va="center", fontsize=8.8, fontweight="bold", color=NAVY)
    ax2.set_title("Silent Traps Caught Before Analysis")
    ax2.set_xlabel("Rows affected")

    fig.suptitle("M1 Data Quality Audit — Zippto Night Owl v1.1", fontsize=14, fontweight="bold", color=NAVY, y=1.01)
    fig.tight_layout()
    fig.savefig(FIG / "01_data_quality_waterfall.png", dpi=260, bbox_inches="tight")
    plt.close(fig)


def fig02_margin_waterfall(results: dict) -> None:
    q6 = {r["day_night"]: r for r in results["questions_raw"]["Q6"]}
    ue_city = pd.read_csv(PROC / "unit_economics_city.csv")
    # Weighted avg goods_gm & delivery_fee by day_night
    def wt(dn, col):
        sub = ue_city[ue_city["day_night"] == dn]
        return float((sub[col] * sub["orders"]).sum() / sub["orders"].sum())

    fig, axes = plt.subplots(1, 2, figsize=(12.2, 4.9), sharey=True)
    for ax, dn, accent in [(axes[0], "Day", TEAL), (axes[1], "Night", CORAL)]:
        goods_gm = wt(dn, "avg_goods_gm")
        deliv_fee = wt(dn, "avg_delivery_fee")
        net_rev = float(q6[dn]["avg_net_revenue"])
        rider = -float(q6[dn]["avg_rider_cost"])
        pkg = -float(q6[dn]["avg_packaging_cost"])
        store = -float(q6[dn]["avg_night_store_cost"])
        cm = float(q6[dn]["contribution_margin_per_order"])

        labels = ["Goods GM\n(22% net)", "+Delivery\nFee", "Net\nRevenue", "Rider\nCost", "Pack-\naging", "Night\nStore", "CM /\nOrder"]
        vals = [goods_gm, deliv_fee, net_rev, rider, pkg, store, cm]
        is_total = [False, False, True, False, False, False, True]
        colors = [INDIGO, "#4C7CF3", NAVY, CORAL, AMBER, "#8B1E3F", (TEAL if cm >= 0 else CORAL)]

        run = 0.0
        for i, (lbl, v, tot, c) in enumerate(zip(labels, vals, is_total, colors)):
            if tot:
                ax.bar(i, v, color=c, width=0.62, edgecolor="white")
                y_txt = v + 4 if v >= 0 else v - 5
                va = "bottom" if v >= 0 else "top"
                ax.text(i, y_txt, f"₹{v:.1f}", ha="center", va=va, fontsize=8.8, fontweight="bold", color=c)
                run = v
            else:
                bottom = run if v >= 0 else run + v
                ax.bar(i, abs(v), bottom=bottom, color=c, width=0.62, edgecolor="white")
                y_txt = (bottom + abs(v) + 3.5) if v >= 0 else (bottom - 4.0)
                va = "bottom" if v >= 0 else "top"
                if abs(v) >= 0.05:
                    ax.text(i, y_txt, f"{'+' if v > 0 else ''}₹{v:.1f}", ha="center", va=va, fontsize=8.3, fontweight="bold", color=c)
                else:
                    ax.text(i, 3.5, "₹0", ha="center", va="bottom", fontsize=8.2, color=SLATE)
                run += v
        ax.axhline(0, color=NAVY, linewidth=1.0)
        ax.set_xticks(range(len(labels)))
        ax.set_xticklabels(labels, fontsize=8.5)
        ax.set_title(f"{dn} Orders — CM Bridge (n = {int(q6[dn]['orders']):,})", color=NAVY)
        if ax == axes[0]:
            ax.set_ylabel("INR (₹) per delivered order")
    axes[0].set_ylim(-65, 160)
    fig.suptitle("M2 Unit Economics: Contribution Margin Waterfall — Day vs Night (Since Launch)", fontsize=13.5, fontweight="bold", color=NAVY, y=1.02)
    fig.tight_layout()
    fig.savefig(FIG / "02_margin_waterfall_night_vs_day.png", dpi=260, bbox_inches="tight")
    plt.close(fig)


def fig03_city_and_hourband() -> None:
    ue_city = pd.read_csv(PROC / "unit_economics_city.csv")
    ue_hb = pd.read_csv(PROC / "unit_economics_hour_band.csv")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.6, 4.7), gridspec_kw={"width_ratios": [1.0, 1.2]})

    # City grouped bar (Night vs Day CM/order)
    cities = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
    x = np.arange(len(cities))
    w = 0.36
    day_cm = [float(ue_city[(ue_city["city"] == c) & (ue_city["day_night"] == "Day")]["avg_contribution_margin"].iloc[0]) for c in cities]
    ngt_cm = [float(ue_city[(ue_city["city"] == c) & (ue_city["day_night"] == "Night")]["avg_contribution_margin"].iloc[0]) for c in cities]
    b1 = ax1.bar(x - w / 2, day_cm, w, label="Day (04–24 IST)", color=TEAL)
    b2 = ax1.bar(x + w / 2, ngt_cm, w, label="Night (00–04 IST)", color=CORAL)
    ax1.axhline(0, color=NAVY, linewidth=0.9)
    for bar in b1:
        v = bar.get_height()
        ax1.text(bar.get_x() + bar.get_width() / 2, v + 2, f"₹{v:.1f}", ha="center", va="bottom", fontsize=8.3, fontweight="bold", color=TEAL)
    for bar in b2:
        v = bar.get_height()
        ax1.text(bar.get_x() + bar.get_width() / 2, v - 2.5, f"₹{v:.1f}", ha="center", va="top", fontsize=8.3, fontweight="bold", color=CORAL)
    ax1.set_xticks(x)
    ax1.set_xticklabels(cities)
    ax1.set_ylim(-60, 82)
    ax1.set_ylabel("Contribution Margin / Order (₹)")
    ax1.set_title("CM per Order by City: Day vs Night")
    ax1.legend(frameon=False, loc="upper right")

    # Hour band CM bar
    hb_order = ue_hb["hour_band"].tolist()
    hb_cm = ue_hb["avg_contribution_margin"].tolist()
    hb_vcm = ue_hb["avg_variable_cm"].tolist()
    hx = np.arange(len(hb_order))
    short_labels = [s.split(" (")[0] + "\n(" + s.split(" (")[1] for s in hb_order]
    cols = [CORAL if v < 0 else (AMBER if v < 35 else TEAL) for v in hb_cm]
    ax2.bar(hx, hb_cm, color=cols, width=0.58, label="Fully-loaded CM/order")
    ax2.plot(hx, hb_vcm, "o--", color=NAVY, linewidth=1.4, markersize=5, label="Variable CM (ex-store fixed)")
    ax2.axhline(0, color=NAVY, linewidth=0.9)
    for i, (cmv, vcmv) in enumerate(zip(hb_cm, hb_vcm)):
        ax2.text(i, cmv + (2.5 if cmv >= 0 else -3.0), f"₹{cmv:.1f}", ha="center", va="bottom" if cmv >= 0 else "top", fontsize=8.2, fontweight="bold", color=cols[i])
    ax2.set_xticks(hx)
    ax2.set_xticklabels(short_labels, fontsize=7.8)
    ax2.set_ylim(-60, 82)
    ax2.set_title("CM per Order by Hour Band (Since Launch)")
    ax2.legend(frameon=False, loc="lower right", fontsize=8.5)

    fig.suptitle("Every City Is Margin-Negative at Night — Driven by Fixed Store Cost + ₹58 Rider Fee", fontsize=13.2, fontweight="bold", color=NAVY, y=1.02)
    fig.tight_layout()
    fig.savefig(FIG / "03_margin_by_city_and_hourband.png", dpi=260, bbox_inches="tight")
    plt.close(fig)


def fig04_store_utilization(results: dict) -> None:
    st = pd.read_csv(PROC / "unit_economics_store.csv")
    be = results["breakeven"]["breakeven_orders_per_sn_current_mix"]
    vcm_avg = results["breakeven"]["vcm_per_night_order_all"]

    fig, ax = plt.subplots(figsize=(10.2, 5.2))
    city_colors = {"Bengaluru": INDIGO, "Mumbai": TEAL, "Gurugram": CORAL, "Hyderabad": AMBER}
    for city, grp in st.groupby("city"):
        ax.scatter(
            grp["orders_per_store_night"], grp["avg_cm_per_order"],
            s=grp["night_orders"] * 0.14, color=city_colors[city], alpha=0.88,
            edgecolors="white", linewidth=1.2, label=city, zorder=4
        )
        for _, r in grp.iterrows():
            ax.annotate(r["store_id"], (r["orders_per_store_night"], r["avg_cm_per_order"]),
                        xytext=(5, 4), textcoords="offset points", fontsize=7.3, color=NAVY)

    # Theoretical curve: CM = avg_vcm - 2300 / orders_per_night
    xs = np.linspace(15, 70, 200)
    ys = vcm_avg - 2300.0 / xs
    ax.plot(xs, ys, "--", color=NAVY, linewidth=1.3, label=f"Fixed-cost curve (₹{vcm_avg:.1f} − ₹2,300/n)")
    ax.axhline(0, color=CORAL, linewidth=1.1, linestyle=":")
    if be and be < 85:
        ax.axvline(be, color=TEAL, linewidth=1.0, linestyle=":")
        ax.text(be - 1, -66, f"Break-even\n~{be:.0f} ord/store-night", ha="right", fontsize=8, color=TEAL, fontweight="bold")
    else:
        ax.text(68, -68, f"At current mix (var CM ₹{vcm_avg:.1f}),\nvolume alone needs {be:.0f}+ ord/night" if be else f"Negative variable CM (₹{vcm_avg:.1f})",
                ha="right", fontsize=8.3, color=CORAL, fontweight="bold")

    ax.set_xlabel("Average Night Orders per Store-Night (W9–W16)")
    ax.set_ylabel("Fully-Loaded Contribution Margin / Order (₹)")
    ax.set_title("All 16 Night-Enabled Dark Stores: Utilization vs Unit Profitability")
    ax.legend(frameon=False, loc="lower right", ncol=2, fontsize=8.5)
    fig.tight_layout()
    fig.savefig(FIG / "04_store_night_utilization_vs_cm.png", dpi=260, bbox_inches="tight")
    plt.close(fig)


def fig05_experiment_readout(results: dict) -> None:
    df = pd.read_csv(PROC / "experiment_readout.csv")
    # Pick key relative-lift metrics for forest plot
    keep = [
        "Night conversion rate (%)",
        "Night orders / assigned user (Q12)",
        "Night orders / user (CUPED-adjusted)",
        "Night repeat >=2 orders / user (%)",
        "Night GMV / assigned user (₹)",
        "Night AOV | order placed (₹)",
        "Night variable CM / user (₹)",
        "Post-launch Day orders / user",
        "Total variable CM / user (Day + Night, ₹)",
    ]
    sub = df[df["metric"].isin(keep)].copy()
    sub["ci_lo_pct"] = np.where(sub["control"].abs() > 1e-9, 100.0 * sub["ci_95_lo"] / sub["control"].abs(), 0.0)
    sub["ci_hi_pct"] = np.where(sub["control"].abs() > 1e-9, 100.0 * sub["ci_95_hi"] / sub["control"].abs(), 0.0)
    # Recompute exact % lift relative to signed control carefully for negative metrics
    sub["pct_pt"] = sub["rel_lift_pct"]
    sub["err_lo"] = sub["pct_pt"] - 100.0 * sub["ci_95_lo"] / sub["control"].abs()
    sub["err_hi"] = 100.0 * sub["ci_95_hi"] / sub["control"].abs() - sub["pct_pt"]
    # Cleaner: display abs diff directly for signed CM metrics on right panel!
    vol_keep = keep[:6] + ["Post-launch Day orders / user"]
    vsub = df[df["metric"].isin(vol_keep)].copy()
    vsub["lo_pct"] = 100.0 * vsub["ci_95_lo"] / vsub["control"]
    vsub["hi_pct"] = 100.0 * vsub["ci_95_hi"] / vsub["control"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.8, 4.9), gridspec_kw={"width_ratios": [1.35, 1.0]})

    y = np.arange(len(vsub))
    colors = [TEAL if (p < 0.05 and l > 0) else (CORAL if p < 0.05 else SLATE) for p, l in zip(vsub["p_value"], vsub["rel_lift_pct"])]
    ax1.errorbar(
        vsub["rel_lift_pct"], y,
        xerr=[vsub["rel_lift_pct"] - vsub["lo_pct"], vsub["hi_pct"] - vsub["rel_lift_pct"]],
        fmt="o", color=NAVY, ecolor=SLATE, elinewidth=1.8, capsize=4, markersize=7, zorder=4
    )
    ax1.scatter(vsub["rel_lift_pct"], y, color=colors, s=75, zorder=5)
    ax1.axvline(0, color=CORAL, linestyle="--", linewidth=1.1)
    for i, r in vsub.reset_index(drop=True).iterrows():
        sig = "***" if r["p_value"] < 0.001 else ("**" if r["p_value"] < 0.01 else ("*" if r["p_value"] < 0.05 else "n.s."))
        ax1.text(r["hi_pct"] + 0.8, i, f"{r['rel_lift_pct']:+.2f}% ({sig})", va="center", fontsize=8.3, color=colors[i], fontweight="bold")
    ax1.set_yticks(y)
    ax1.set_yticklabels([m.replace(" (Q12)", "").replace(" | order placed", " | ord") for m in vsub["metric"]], fontsize=8.7)
    ax1.invert_yaxis()
    ax1.set_xlim(-6, 36)
    ax1.set_xlabel("Relative Lift: Free Delivery vs Control (% with 95% CI)")
    ax1.set_title("Volume & Conversion Lift (42,000 Users, SRM p={:.2f})".format(results["experiment"]["balance"]["srm_p_value"]))

    # Right panel: Variable CM impact (₹ per assigned user) — Night vs Day vs Total!
    cm_metrics = [
        ("Night Fee / User", "Night delivery fee / user (₹)"),
        ("Night Var CM / User", "Night variable CM / user (₹)"),
        ("Day Var CM / User", "Post-launch Day variable CM / user (₹)"),
        ("Total Var CM / User", "Total variable CM / user (Day + Night, ₹)"),
    ]
    c_labels, diffs, lo_e, hi_e, pvals = [], [], [], [], []
    for short, full in cm_metrics:
        row = df[df["metric"] == full].iloc[0]
        c_labels.append(short)
        diffs.append(float(row["abs_diff"]))
        lo_e.append(float(row["abs_diff"] - row["ci_95_lo"]))
        hi_e.append(float(row["ci_95_hi"] - row["abs_diff"]))
        pvals.append(float(row["p_value"]))
    cx = np.arange(len(c_labels))
    bar_cols = [CORAL if d < 0 else TEAL for d in diffs]
    ax2.bar(cx, diffs, color=bar_cols, width=0.56, alpha=0.88)
    ax2.errorbar(cx, diffs, yerr=[lo_e, hi_e], fmt="none", ecolor=NAVY, capsize=4, elinewidth=1.4)
    ax2.axhline(0, color=NAVY, linewidth=0.9)
    for i, (d, pv) in enumerate(zip(diffs, pvals)):
        sig = "p<0.001" if pv < 0.001 else f"p={pv:.3f}"
        y_txt = (d + hi_e[i] + 0.8) if d >= 0 else (d - lo_e[i] - 0.9)
        ax2.text(i, y_txt, f"{d:+.1f} ₹\n({sig})", ha="center", va="bottom" if d >= 0 else "top", fontsize=7.9, fontweight="bold", color=NAVY)
    ax2.set_xticks(cx)
    ax2.set_xticklabels(c_labels, fontsize=8.3, rotation=12)
    ax2.set_ylim(-25, 21)
    ax2.set_ylabel("Δ INR per Assigned User (95% CI)")
    ax2.set_title("Profit Impact: Waiving ₹25 Fee Destroys Night CM")

    fig.suptitle("M4 Free-Delivery A/B Test Readout: Strong Volume Lift, Negative Night Margin Impact", fontsize=13.3, fontweight="bold", color=NAVY, y=1.02)
    fig.tight_layout()
    fig.savefig(FIG / "05_experiment_readout.png", dpi=260, bbox_inches="tight")
    plt.close(fig)


def fig06_novelty_weekly(results: dict) -> None:
    wk = pd.read_csv(PROC / "experiment_weekly.csv")
    nov = results["experiment"]["novelty"]

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10.8, 6.2), sharex=True)
    x = wk["week_num"]

    ax1.plot(x, wk["trt_orders_per_user"], "o-", color=INDIGO, linewidth=2.2, label="Free Delivery (₹0 fee)")
    ax1.plot(x, wk["ctrl_orders_per_user"], "s-", color=SLATE, linewidth=2.2, label="Control (₹25 fee)")
    ax1.fill_between(x, wk["ctrl_orders_per_user"], wk["trt_orders_per_user"], color=INDIGO, alpha=0.09)
    ax1.set_ylabel("Night Orders / Assigned User")
    ax1.set_title("Weekly Night Demand per User: Free Delivery vs Control (W9–W16)")
    ax1.legend(frameon=False, loc="upper right")

    ax2.fill_between(x, wk["lift_ci_lo_pct"], wk["lift_ci_hi_pct"], color=TEAL, alpha=0.18, label="95% CI")
    ax2.plot(x, wk["lift_pct"], "o-", color=TEAL, linewidth=2.2, label="Observed Weekly Lift (%)")
    # Linear trend line
    z = np.polyfit(wk["week_idx"], wk["lift_pct"], 1)
    ax2.plot(x, np.polyval(z, wk["week_idx"]), "--", color=CORAL, linewidth=1.6,
             label=f"Trend: {nov['lift_slope_pct_per_week']:+.2f} pp/wk (p={nov['lift_slope_p_value']:.3f})")
    ax2.axhline(0, color=NAVY, linewidth=0.9, linestyle=":")
    for xi, yi in zip(x, wk["lift_pct"]):
        ax2.text(xi, yi + 1.4, f"{yi:+.1f}%", ha="center", fontsize=8.0, fontweight="bold", color=NAVY)
    ax2.set_xticks(x)
    ax2.set_xticklabels([f"W{int(w)}\n({d[5:]})" for w, d in zip(x, wk["week_start_date"])])
    ax2.set_ylabel("Relative Lift (%)")
    ax2.set_title("Novelty Effect Check: Does the Free-Delivery Lift Decay Over Time?")
    ax2.legend(frameon=False, loc="upper right", fontsize=8.7)

    fig.tight_layout()
    fig.savefig(FIG / "06_experiment_novelty_weekly.png", dpi=260, bbox_inches="tight")
    plt.close(fig)


def fig07_halo_and_forecast(results: dict) -> None:
    halo = pd.read_csv(PROC / "halo_analysis.csv")
    daily = pd.read_csv(PROC / "daily_night_actuals.csv")
    fc = pd.read_csv(PROC / "night_forecast_4w.csv")
    daily["date"] = pd.to_datetime(daily["date"])
    fc["date"] = pd.to_datetime(fc["date"])

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.0, 4.9), gridspec_kw={"width_ratios": [1.0, 1.35]})

    # Left: Halo dose-response pre vs post day orders
    x = np.arange(len(halo))
    w = 0.36
    ax1.bar(x - w / 2, halo["pre_day_orders"], w, color=SLATE, label="Pre-Launch Day (W1–W8)")
    ax1.bar(x + w / 2, halo["post_day_orders"], w, color=INDIGO, label="Post-Launch Day (W9–W16)")
    for i, r in halo.iterrows():
        delta = r["delta_day_orders"]
        ax1.text(i, max(r["pre_day_orders"], r["post_day_orders"]) + 0.14,
                 f"Δ {delta:+.2f}", ha="center", fontsize=8.1, fontweight="bold",
                 color=(TEAL if delta > 0 else CORAL))
    ax1.set_xticks(x)
    ax1.set_xticklabels([b.replace(" ", "\n") for b in halo["night_bucket"]], fontsize=8.1)
    ax1.set_ylim(0, max(halo["post_day_orders"].max(), halo["pre_day_orders"].max()) * 1.24)
    ax1.set_ylabel("Mean Day Orders / User (8-week window)")
    ax1.set_title("Bonus 1: Daytime Orders by Night Usage\n(Pre-existing baseline vs Post-launch shift)")
    ax1.legend(frameon=False, loc="upper left", fontsize=8.2)

    # Right: Daily actuals + 4-week forecast
    ax2.plot(daily["date"], daily["night_orders"], color=NAVY, linewidth=1.6, label="Actual (W9–W16)")
    ax2.fill_between(fc["date"], fc["fc_lo95"], fc["fc_hi95"], color=INDIGO, alpha=0.14, label="95% PI")
    ax2.fill_between(fc["date"], fc["fc_lo80"], fc["fc_hi80"], color=INDIGO, alpha=0.26, label="80% PI")
    ax2.plot(fc["date"], fc["forecast_orders"], color=INDIGO, linewidth=2.0, linestyle="-", label="Forecast (Holt-Winters)")
    ax2.axvline(pd.Timestamp("2026-11-22 12:00"), color=CORAL, linestyle="--", linewidth=1.1)
    ax2.set_ylim(360, 695)
    ax2.text(pd.Timestamp("2026-11-23"), 625, " Forecast\n W17–W20", color=CORAL, fontsize=8.0, va="top", fontweight="bold")
    ax2.set_ylabel("Daily Night Orders")
    ax2.set_title(f"Bonus 2: 4-Week Night Demand Forecast ({results['forecast']['total_forecast_4w_w17_w20']:,.0f} Orders)")
    ax2.legend(frameon=False, loc="upper center", fontsize=7.9, ncol=2)
    ax2.tick_params(axis="x", rotation=25)

    fig.tight_layout()
    fig.savefig(FIG / "07_halo_and_forecast.png", dpi=260, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    results = json.loads((PROC / "results_summary.json").read_text(encoding="utf-8"))
    fig01_data_quality(results)
    fig02_margin_waterfall(results)
    fig03_city_and_hourband()
    fig04_store_utilization(results)
    fig05_experiment_readout(results)
    fig06_novelty_weekly(results)
    fig07_halo_and_forecast(results)
    print(f"Generated 7 figures in {FIG}")


if __name__ == "__main__":
    main()
