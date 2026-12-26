"""Generates executive Markdown + PDF deliverables using ReportLab + DejaVuSans:
  - reports/CFO_Memo.md & reports/CFO_Memo.pdf (STRICTLY 1 PAGE!)
  - reports/Full_Analysis_Report.md & reports/Full_Analysis_Report.pdf (M1-M7 + Bonus)
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm, mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"
FIG = REPORTS / "figures"

# Register Unicode TrueType fonts shipped inside Matplotlib (supports ₹, −, ×, →, Δ, ≥, ≤)
FONT_DIR = Path(matplotlib.__file__).resolve().parent / "mpl-data" / "fonts" / "ttf"
pdfmetrics.registerFont(TTFont("DV", str(FONT_DIR / "DejaVuSans.ttf")))
pdfmetrics.registerFont(TTFont("DVB", str(FONT_DIR / "DejaVuSans-Bold.ttf")))
pdfmetrics.registerFont(TTFont("DVI", str(FONT_DIR / "DejaVuSans-Oblique.ttf")))
pdfmetrics.registerFont(TTFont("DVM", str(FONT_DIR / "DejaVuSansMono.ttf")))
pdfmetrics.registerFontFamily("DV", normal="DV", bold="DVB", italic="DVI", boldItalic="DVB")

# Brand palette
NAVY = colors.HexColor("#111B33")
INDIGO = colors.HexColor("#2E4BA6")
TEAL = colors.HexColor("#0F9D8A")
CORAL = colors.HexColor("#D94848")
AMBER = colors.HexColor("#E08B1F")
SLATE = colors.HexColor("#475569")
LIGHT_BG = colors.HexColor("#F1F5F9")
SOFT_BLUE = colors.HexColor("#EEF2FF")
SOFT_GREEN = colors.HexColor("#ECFDF5")
SOFT_RED = colors.HexColor("#FEF2F2")
BORDER = colors.HexColor("#CBD5E1")


def write_cfo_memo_md(results: dict) -> None:
    md = """# CFO DECISION MEMORANDUM — ZIPPTO NIGHT OWL (00:00–04:00 IST)

**To:** Chief Financial Officer & Head of Growth | **From:** Data Analytics | **Date:** 26 November 2026 | **Period:** W9–W16 (28 Sep – 22 Nov 2026)

## Decision: Restructure — Do Not Shut Down Nights, and Do Not Subsidize Them

**Keep Night Owl live in Bengaluru & Mumbai, END free night delivery immediately (restore the ₹25 fee across all users), and consolidate Gurugram & Hyderabad from 4 to 2 night-enabled dark stores each.**

Over 8 weeks, Night Owl generated **₹13.56M in Net GMV** (29,343 delivered orders; 16.9% of total volume) but lost **₹6.32 lakh in contribution margin** (−₹21.52/order vs. +₹97.17/order by day). Neither "shut down nights" nor "keep free delivery" is supported by the data. Ending the subsidy and right-sizing low-density stores swings Night Owl from **−₹6.32 lakh to +₹0.27 lakh per 8 weeks** (a **+₹6.59 lakh / 8-week turnaround, ~+₹42.8 lakh annualized**) even under conservative zero-lift and 20%-attrition assumptions.

## 3 Pieces of Evidence

1. **Free night delivery is pure subsidy burn whose volume lift collapsed to zero (Novelty Decay).**
   - While the pooled 8-week A/B test (n = 42,000; SRM p = 0.34) shows **+14.86%** night orders/user (0.7467 vs. 0.6501, p = 1.66e-10), weekly lift **decayed at −4.26 pp/week (p = 0.0022)**: from **+36.6%** in Week 9 to **+7.5%** (p = 0.062) in Week 15 and **−0.03% (p = 0.994)** in Week 16.
   - Waiving ₹25 forfeited **₹3.94 lakh** in fees (62% of the entire Night Owl loss), burning **−₹2.63 lakh in incremental night variable CM (−₹129.20 per incremental order)** and reducing **total Day + Night variable CM by −₹7.47/user (95% CI [−₹13.77, −₹1.16], p = 0.020)**.
2. **Losses are concentrated in low-utilization dark stores in Hyderabad & Gurugram — not the entire channel.**
   - Every night-enabled store incurs **₹2,300/night** fixed cost (**₹20.61 lakh** total across 896 store-nights), plus **₹58/order** rider cost and **₹7/order** packaging. At the **₹25 control fee**, variable CM is **+₹61.99/order**, setting break-even at **37.1 orders/store-night**.
   - **Hyderabad (−₹52.14/order; −₹2.64L)** and **Gurugram (−₹50.65/order; −₹2.65L)** drive **83.8%** of total losses at just **22.6 and 23.4 orders/store-night**. At zero free-delivery lift (control baseline), **Bengaluru (4 stores) is already +₹72,585 profitable**, **Mumbai (4 stores) is near break-even (−₹9,080; +₹35,255 at W16 run-rate)**, and pausing 2 stores each in Gurugram & Hyderabad cuts their combined 8-week loss from **−₹4.32L to −₹0.36L**.
3. **Night Owl retains a sticky night cohort — but does NOT create a daytime habit.**
   - **85.7%** of night buyers placed 2+ night orders (**83.3% even in the ₹25-fee control arm**), and cohort retention stays flat at **31–34% weekly from W+1 to W+7**. That justifies keeping nights running in dense hubs.
   - However, Growth's daytime halo thesis fails every test: observational DiD is **−0.053 day orders (p = 0.089)**, ANCOVA is **−0.033 (p = 0.239)**, and the randomized ITT test on `Δ day orders` is **+0.039 (p = 0.125, n.s.)**. Nights must stand on their own P&L.

## Key Risks & Mitigations

| Risk | Why It Matters | Mitigation & Guardrail |
|---|---|---|
| **Delivery SLA drops** when pausing 2 stores each in GGN/HYD | Longer dispatch radius could hurt night on-time % (currently 80.3% vs. 15 min promise) | Keep the 2 highest-density stores per city (`SGUR/SHYD` top performers); pilot 4 weeks; widen night promise 15 → 18–20 min only if SLA falls <75%. |
| **Higher attrition than modeled** (>20%) in GGN/HYD or post-fee churn | Volume drop pushes remaining 2 stores below 37.1 orders/store-night break-even | Trigger automatic review if orders/store-night fall <35 for 2 consecutive weeks; consider testing **₹30–₹35 night fee** or **₹349 minimum basket**. |
| **Refund spoilage exposure** | Night refund rate is **2.72%** vs. 1.81% day (base CM excludes unrecovered COGS) | Worst-case 100% COGS loss drops Night CM by **−₹12.92/order** (−₹21.52 → −₹34.44); track category spoilage & cap NIGHT15 abuse. |
| **Residual experiment caveats** | Benign 3.0-day tenure difference (p = 0.0088); 8-week observation horizon | Re-verify after 4 weeks post-sunset with holdout check on `control` vs. previously free-delivery users to confirm zero backlash churn. |

## 30 / 60 / 90-Day Action Plan

- **Week 17 (Immediate):** Sunset free night delivery (₹25 for all users); saves ~₹49k/week in direct fee burn with minimal steady-state demand loss given W16 parity.
- **Week 17–20 (Pilot):** Consolidate Gurugram & Hyderabad to 2 night stores each; track SLA, attrition, and store CM weekly against our **14,132-order W17–W20 forecast** (Holt-Winters MAPE 2.85%).
- **Day 60–90 (Optimize):** Test **₹30–₹35 night fee** or **₹350 min-order threshold** (current night AOV ₹475 vs. ₹575 day); unlock full profitability in Mumbai (3–4 stores) & GGN/HYD (2 stores) before any new-city expansion.
"""
    (REPORTS / "CFO_Memo.md").write_text(md, encoding="utf-8")


def build_cfo_memo_pdf(results: dict) -> None:
    pdf_path = REPORTS / "CFO_Memo.pdf"
    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        leftMargin=1.15 * cm,
        rightMargin=1.15 * cm,
        topMargin=0.7 * cm,
        bottomMargin=0.65 * cm,
        title="Zippto Night Owl — 1-Page CFO Decision Memorandum",
    )
    W = A4[0] - 2.3 * cm

    s_banner_kicker = ParagraphStyle("bk", fontName="DVB", fontSize=7.2, textColor=colors.HexColor("#93C5FD"), leading=8.5)
    s_banner_title = ParagraphStyle("bt", fontName="DVB", fontSize=12.6, textColor=colors.white, leading=15)
    s_banner_sub = ParagraphStyle("bs", fontName="DV", fontSize=7.2, textColor=colors.HexColor("#DBEAFE"), leading=9)
    s_h2 = ParagraphStyle("h2", fontName="DVB", fontSize=8.6, textColor=NAVY, spaceBefore=4.5, spaceAfter=2, leading=10)
    s_body = ParagraphStyle("bd", fontName="DV", fontSize=7.3, textColor=colors.HexColor("#1E293B"), leading=9.4, spaceAfter=1.2)
    s_bullet = ParagraphStyle("bl", fontName="DV", fontSize=7.15, textColor=colors.HexColor("#1E293B"), leading=9.2, leftIndent=9, bulletIndent=2, spaceAfter=1.5)
    s_kpi_val = ParagraphStyle("kv", fontName="DVB", fontSize=10.2, textColor=NAVY, alignment=TA_CENTER, leading=12)
    s_kpi_lbl = ParagraphStyle("kl", fontName="DV", fontSize=6.1, textColor=SLATE, alignment=TA_CENTER, leading=7.4)
    s_tbl_h = ParagraphStyle("th", fontName="DVB", fontSize=6.7, textColor=colors.white, leading=8.2)
    s_tbl = ParagraphStyle("td", fontName="DV", fontSize=6.6, textColor=colors.HexColor("#1E293B"), leading=8.3)
    s_foot = ParagraphStyle("ft", fontName="DVI", fontSize=6.2, textColor=SLATE, alignment=TA_CENTER, leading=7.6)

    story = []

    # Header Banner
    banner = Table(
        [[
            Paragraph(
                "CFO DECISION MEMORANDUM · ZIPPTO NIGHT OWL (00:00–04:00 IST)", s_banner_kicker
            )
        ], [
            Paragraph("Keep Nights in Dense Hubs · End Free Delivery · Consolidate Weak Cities", s_banner_title)
        ], [
            Paragraph("To: CFO & Head of Growth  |  From: Data Analytics  |  Data: 316,981 cleaned delivered orders (W1–W16; W9–W16 post-launch, 28 Sep – 22 Nov 2026)  |  Date: 26 Nov 2026", s_banner_sub)
        ]],
        colWidths=[W],
    )
    banner.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), NAVY),
        ("LEFTPADDING", (0, 0), (-1, -1), 11),
        ("RIGHTPADDING", (0, 0), (-1, -1), 11),
        ("TOPPADDING", (0, 0), (0, 0), 7),
        ("BOTTOMPADDING", (0, -1), (-1, -1), 7),
        ("TOPPADDING", (0, 1), (-1, -1), 1.5),
        ("BOTTOMPADDING", (0, 0), (-1, 1), 1),
    ]))
    story.append(banner)
    story.append(Spacer(1, 5))

    # Executive Verdict Strip
    verdict = Table(
        [[Paragraph(
            "<b>EXECUTIVE DECISION:</b>  Neither shut down Night Owl nor continue subsidizing it. Immediately <b>end the ₹0 free-delivery waiver</b> (restore ₹25 across all users), "
            "<b>keep 4 night stores in Bengaluru & Mumbai</b>, and <b>pause 2 of 4 night stores each in Gurugram & Hyderabad</b>. "
            "Under conservative zero-lift control volume + 20% consolidation attrition, 8-week Night CM swings from <b>−₹6.32 lakh to +₹0.27 lakh (+₹6.59L / 8 wks; ~+₹42.8L/yr)</b>.",
            ParagraphStyle("verd", fontName="DV", fontSize=7.75, textColor=NAVY, leading=10.3),
        )]],
        colWidths=[W],
    )
    verdict.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), SOFT_GREEN),
        ("BOX", (0, 0), (-1, -1), 0.9, TEAL),
        ("LINEBEFORE", (0, 0), (0, -1), 3.5, TEAL),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(verdict)
    story.append(Spacer(1, 5))

    # 5-KPI Strip
    kpis = [
        ("−₹21.52", "Night CM / Order\n(vs. +₹97.17 Day)"),
        ("−₹6.32L", "8-Week Night Loss\n(29,343 Orders)"),
        ("−0.03%", "W16 Free-Deliv Lift\n(p = 0.994 · Decayed)"),
        ("37.1 ord", "Break-Even / Store-Night\n(@ ₹25 Fee, ₹62 VCM)"),
        ("+₹42.8L/yr", "Est. Turnaround Swing\n(Conservative Scenario)"),
    ]
    kpi_tbl = Table(
        [[Paragraph(v, s_kpi_val) for v, _ in kpis], [Paragraph(l.replace("\n", "<br/>"), s_kpi_lbl) for _, l in kpis]],
        colWidths=[W / 5.0] * 5,
    )
    kpi_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG),
        ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
        ("TOPPADDING", (0, 0), (-1, 0), 5),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 1),
        ("TOPPADDING", (0, 1), (-1, 1), 1),
        ("BOTTOMPADDING", (0, 1), (-1, 1), 4.5),
    ]))
    story.append(kpi_tbl)
    story.append(Spacer(1, 4))

    # 3 Evidence Pillars
    story.append(Paragraph("THREE PIECES OF EVIDENCE", s_h2))
    story.append(HRFlowable(width="100%", thickness=0.8, color=INDIGO, spaceAfter=3))

    story.append(Paragraph(
        "<b>1. Free night delivery is subsidy burn — its lift collapsed completely by Week 16.</b>", s_body
    ))
    story.append(Paragraph(
        "Across 42,000 randomized users (SRM p = 0.34; pre-launch day orders p = 0.83), pooled 8-week night orders/user rose <b>+14.86%</b> (0.7467 vs. 0.6501, p = 1.66e−10). "
        "However, week-by-week tracking uncovers <b>severe novelty decay (−4.26 pp/week, p = 0.0022)</b>: lift fell from <b>+36.6% (W9)</b> to <b>+7.5% (W15, p = 0.062)</b> and <b>−0.03% (W16, p = 0.994)</b>. "
        "Waiving ₹25 forfeited <b>₹3,93,850</b> (62% of total Night Owl losses), destroying <b>−₹2,63,248</b> in incremental variable CM (<b>−₹129.20 per incremental order</b>) and lowering "
        "<b>combined Day + Night variable CM by −₹7.47/user (95% CI [−₹13.77, −₹1.16], p = 0.020)</b>.", s_bullet, bulletText="•"
    ))

    story.append(Paragraph(
        "<b>2. Losses concentrate in low-density Hyderabad & Gurugram dark stores — not the entire channel.</b>", s_body
    ))
    story.append(Paragraph(
        "Fixed night store cost (₹2,300 × 896 store-nights = <b>₹20.61L</b>, or ₹70.23/order) plus ₹58 rider and ₹7 packaging requires <b>37.1 orders/store-night</b> to break even at the ₹25 control fee (variable CM = <b>+₹61.99/order</b> vs. +₹37.26 free). "
        "<b>Hyderabad (−₹52.14/ord, −₹2.64L)</b> and <b>Gurugram (−₹50.65/ord, −₹2.65L)</b> generate <b>83.8%</b> of losses at only 22.6–23.4 orders/store-night. At control-baseline volume (zero subsidy lift), "
        "<b>Bengaluru (4 stores) is already +₹72,585 profitable</b>, and pausing 2 stores each in GGN/HYD slashes their combined loss by 92% (from −₹4.32L to −₹0.36L even after a 20% attrition haircut).", s_bullet, bulletText="•"
    ))

    story.append(Paragraph(
        "<b>3. Night Owl builds a sticky night cohort — but does NOT drive daytime habit (no halo effect).</b>", s_body
    ))
    story.append(Paragraph(
        "Of 8,968 night buyers, <b>85.7% repeated</b> (83.3% even while paying ₹25 in control), and weekly cohort retention holds flat at <b>31–34% from W+1 to W+7</b> — validating Night Owl in dense hubs. "
        "Yet Growth's daytime halo thesis fails every test: naive post-launch diff = +0.002 ord (p = 0.96); DiD = <b>−0.053 ord (p = 0.089)</b>; ANCOVA = <b>−0.033 ord (p = 0.239)</b>; "
        "causal ITT on Δ day orders = <b>+0.039 ord (p = 0.125)</b>. Night Owl must be justified on standalone unit economics.", s_bullet, bulletText="•"
    ))

    story.append(Spacer(1, 3))
    # Embed side-by-side compact mini chart (Figure 6 novelty + Figure 2/3 summary) using compact height!
    mini_row = Table(
        [[
            Image(str(FIG / "03_margin_by_city_and_hourband.png"), width=W * 0.495, height=2.75 * cm, kind="proportional"),
            Image(str(FIG / "06_experiment_novelty_weekly.png"), width=W * 0.495, height=2.75 * cm, kind="proportional"),
        ]],
        colWidths=[W * 0.50, W * 0.50],
    )
    mini_row.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("BOX", (0, 0), (0, 0), 0.4, BORDER),
        ("BOX", (1, 0), (1, 0), 0.4, BORDER),
        ("LEFTPADDING", (0, 0), (-1, -1), 2),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ]))
    story.append(mini_row)
    story.append(Spacer(1, 4))

    # City Turnaround Table
    story.append(Paragraph("CONSERVATIVE 8-WEEK CITY TURNAROUND BRIDGE (CONTROL BASELINE = ZERO FREE-DELIVERY LIFT)", s_h2))
    story.append(HRFlowable(width="100%", thickness=0.8, color=INDIGO, spaceAfter=3))
    t_data = [
        [Paragraph(h, s_tbl_h) for h in ["City", "Actual Orders", "Ord / SN (4s)", "Ctrl VCM/Ord", "Actual CM (8w)", "End Free Only (4s)", "Recommended Footprint", "Rec. CM (8w)"]],
        [Paragraph(x, s_tbl) for x in ["Bengaluru", "10,070", "45.0", "₹61.83", "−₹17,816", "+₹72,585", "Keep 4 stores @ ₹25", "+₹72,585"]],
        [Paragraph(x, s_tbl) for x in ["Mumbai", "8,973", "40.1", "₹61.93", "−₹84,422", "−₹9,080*", "Keep 4 stores @ ₹25", "−₹9,080*"]],
        [Paragraph(x, s_tbl) for x in ["Gurugram", "5,239", "23.4", "₹61.08", "−₹2,65,380", "−₹2,22,490", "Pause 2 → 2 stores (−20%)", "−₹23,432"]],
        [Paragraph(x, s_tbl) for x in ["Hyderabad", "5,061", "22.6", "₹63.28", "−₹2,63,896", "−₹2,09,280", "Pause 2 → 2 stores (−20%)", "−₹12,864"]],
        [Paragraph(f"<b>{x}</b>", s_tbl) for x in ["TOTAL", "29,343", "32.8", "₹61.99", "−₹6,31,513", "−₹3,68,265", "12 stores @ ₹25 fee", "+₹27,209"]],
    ]
    city_tbl = Table(t_data, colWidths=[W * f for f in [0.115, 0.105, 0.10, 0.105, 0.125, 0.135, 0.20, 0.115]])
    city_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -2), [colors.white, LIGHT_BG]),
        ("BACKGROUND", (0, -1), (-1, -1), SOFT_BLUE),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
        ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
        ("ALIGN", (6, 1), (6, -1), "LEFT"),
        ("TOPPADDING", (0, 0), (-1, -1), 3.2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.2),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(city_tbl)
    story.append(Paragraph("*At W16 steady-state velocity Mumbai earns +₹35,255/8 wks under 4 stores; testing a ₹30–₹35 fee or 3 stores turns it strongly positive.", ParagraphStyle("fn", fontName="DVI", fontSize=6.3, textColor=SLATE, spaceBefore=1.5, spaceAfter=4)))

    # Risks + Action Plan side-by-side compact table
    story.append(Paragraph("KEY RISKS, MITIGATIONS & 90-DAY EXECUTION PLAN", s_h2))
    story.append(HRFlowable(width="100%", thickness=0.8, color=INDIGO, spaceAfter=3))
    r_data = [
        [Paragraph("Risk", s_tbl_h), Paragraph("Exposure / Evidence", s_tbl_h), Paragraph("Mitigation & Guardrail", s_tbl_h)],
        [Paragraph("<b>SLA degradation</b>", s_tbl), Paragraph("Pausing 2 stores in GGN/HYD widens radius (current on-time: 80.3% vs 15m).", s_tbl), Paragraph("Retain top-2 dense stores per city; widen night promise 15→18–20m only if SLA &lt;75%.", s_tbl)],
        [Paragraph("<b>Consolidation churn</b>", s_tbl), Paragraph("If demand drops &gt;20% after fee/store change, stores slip below 37.1 ord/night.", s_tbl), Paragraph("Monitor weekly vs 14,132-ord W17–W20 forecast (MAPE 2.85%); trigger review if &lt;35 ord/SN.", s_tbl)],
        [Paragraph("<b>Refund / COGS loss</b>", s_tbl), Paragraph("Night refund rate is 2.72% vs 1.81% day. Worst-case 100% loss = −₹34.44/ord.", s_tbl), Paragraph("Audit night spoilage & cap promo misuse; verify recovery rate before expanding SKUs.", s_tbl)],
        [Paragraph("<b>Experiment caveat</b>", s_tbl), Paragraph("Benign −3.0d tenure imbalance (p=0.009); 8-week horizon may miss long-run effects.", s_tbl), Paragraph("Hold out 10% monitor cohort for 4 wks post-sunset to verify zero backlash churn.", s_tbl)],
    ]
    rtbl = Table(r_data, colWidths=[W * 0.17, W * 0.39, W * 0.44])
    rtbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), INDIGO),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 4.5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4.5),
    ]))
    story.append(rtbl)
    story.append(Spacer(1, 5))

    plan_tbl = Table(
        [[
            Paragraph("<b>Week 17 (Immediate):</b> Sunset ₹0 delivery waiver (restore ₹25 for all). Saves ~₹49k/wk fee burn immediately.", s_tbl),
            Paragraph("<b>Weeks 17–20 (Pilot):</b> Pause 2 stores each in GGN & HYD; track SLA, orders/SN vs 14,132 forecast, and refund rate.", s_tbl),
            Paragraph("<b>Days 60–90 (Scale):</b> Test ₹30–₹35 fee or ₹350 min cart (night AOV ₹475 vs ₹575 day) before any new-city launch.", s_tbl),
        ]],
        colWidths=[W / 3.0] * 3,
    )
    plan_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), SOFT_BLUE),
        ("BOX", (0, 0), (-1, -1), 0.6, INDIGO),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER),
        ("TOPPADDING", (0, 0), (-1, -1), 4.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(plan_tbl)
    story.append(Spacer(1, 5))
    story.append(Paragraph(
        "Source: Strictly Zippto Night Owl v1.1 dataset (340,249 raw → 316,981 clean delivered orders; SQL + Python verified, 0 test failures). Full report, SQL & live dashboard in repository.",
        s_foot,
    ))

    doc.build(story)
    print(f"Built {pdf_path}")


def build_full_report(results: dict) -> None:
    dq = pd.read_csv(PROC / "data_quality_log.csv")
    q_df = pd.read_csv(PROC / "q1_to_q12_answers.csv")
    ue_city = pd.read_csv(PROC / "unit_economics_city.csv")
    ue_hb = pd.read_csv(PROC / "unit_economics_hour_band.csv")
    exp_r = pd.read_csv(PROC / "experiment_readout.csv")
    exp_w = pd.read_csv(PROC / "experiment_weekly.csv")
    fc_bt = pd.read_csv(PROC / "forecast_backtest.csv")
    be = results["breakeven"]
    bal = results["experiment"]["balance"]
    nov = results["experiment"]["novelty"]
    ue_t = results["experiment"]["unit_economics_of_test"]
    halo = results["halo_analysis"]
    fc_s = results["forecast"]

    # 1. Markdown Full Report
    md_lines = [
        "# Zippto Night Owl (v1.1) — Complete Analytics & Decision Report",
        "",
        "**India AI Open, Round 2 — Data Analyst (Build)**  ",
        "**Dataset:** Strictly the 9 original files inside `zippto_night_owl_v1.1.zip` (`orders.csv`, `customers.csv`, `stores.csv`, `riders.csv`, `experiment_assignment.csv`, `cost_sheet.json`, `cost_rider_by_hour.csv`, `questions.md`, `README.md`).  ",
        "**Period:** 16 complete weeks, 3 Aug – 22 Nov 2026 (W1–W8 pre-launch; W9–W16 post-launch since **28 Sep 2026, 00:00 IST**).",
        "",
        "---",
        "",
        "## Executive Summary & Headline Verdict",
        "",
        "Zippto launched midnight-to-4 AM delivery (`Night`) across 4 cities (16 night-enabled dark stores) in Week 9 and ran a randomized 50/50 free-delivery fee waiver (₹0 vs. ₹25) on 42,000 users.",
        "",
        "- **Recommendation:** **Keep Night Owl in Bengaluru & Mumbai, immediately end free night delivery (restore ₹25 fee), and consolidate Gurugram & Hyderabad from 4 → 2 night-enabled dark stores each.**",
        "- **Financial Impact:** Swings 8-week Night CM from **−₹6,31,513** (−₹21.52/order) to **+₹27,209** under conservative control-baseline demand + 20% consolidation attrition (**+₹6.59 lakh / 8 weeks, ~+₹42.8 lakh/year**).",
        "- **Why NOT shut down all nights?** 85.7% of night buyers repeat (83.3% even paying ₹25), cohort retention stays flat at 31–34%/week, and Bengaluru already makes **+₹72,585** at control volume.",
        "- **Why NOT keep free delivery?** The +14.86% overall lift is **100% novelty decay** (+36.6% in W9 → **−0.03%, p=0.994 in W16**), while costing **₹129.20 per incremental order** and destroying **−₹7.47/user** in combined Day+Night variable CM (p=0.020).",
        "- **Does Night build a daytime habit?** **No.** All four causal/quasi-causal tests (naive post-launch, DiD, ANCOVA, randomized ITT) show zero statistically significant daytime lift.",
        "",
        "---",
        "",
        "## M1 · Data Quality Audit (Before & After)",
        "",
        "![M1 Data Quality](figures/01_data_quality_waterfall.png)",
        "",
        "| ID | Issue | Rows Affected | Before | After | Fix & Verification |",
        "|---|---|---:|---:|---:|---|",
    ]
    for _, r in dq.iterrows():
        md_lines.append(f"| {r['issue_id']} | {r['issue']} | {int(r['rows_affected_raw']):,} | {int(r['rows_before']):,} | {int(r['rows_after']):,} | {r['fix']} |")

    md_lines += [
        "",
        "### Row Conservation Equation",
        "`340,249 raw rows − 3,702 duplicates − 900 unique test orders − 10,005 unique refund rows − 8,661 cancelled orders = 316,981 clean delivered orders`.",
        "",
        "---",
        "",
        "## M2 · Unit Economics (Margin Build-Up, City, Hour Band & Stores)",
        "",
        "![M2 Waterfall](figures/02_margin_waterfall_night_vs_day.png)",
        "![M2 City and Hour Band](figures/03_margin_by_city_and_hourband.png)",
        "![M2 Stores](figures/04_store_night_utilization_vs_cm.png)",
        "",
        "**Are night orders margin-positive?** **No — at the current blended mix, night orders lose −₹21.52/order** (variable CM = +₹48.71/order minus ₹70.23/order allocated fixed store cost across 896 store-nights), vs. **+₹97.17/order** during the day.",
        "",
        "- **Total Fixed Night Store Cost:** 16 stores × 56 nights × ₹2,300 = **₹20,60,800** (min 10, max 66 orders/store-night; 0 zero-order store-nights, scaffolded structurally via `CROSS JOIN`).",
        f"- **Break-Even Orders / Store-Night:** Current blended mix (₹{be['vcm_per_night_order_all']:.2f} VCM) = **{be['breakeven_orders_per_sn_current_mix']}** | At ₹25 fee (₹{be['vcm_per_night_order_control']:.2f} VCM) = **{be['breakeven_orders_per_sn_at_25_fee']}** | At ₹0 fee (₹{be['vcm_per_night_order_free_delivery']:.2f} VCM) = **{be['breakeven_orders_per_sn_at_0_fee']}**.",
        f"- **Refund Accounting Sensitivity (Night CM/order):** Base `cost_sheet.json` = **₹{be['refund_sensitivity_night_cm_base']:.2f}** | 22% margin clawback on refunded GMV = **₹{be['refund_sensitivity_night_cm_22pct_clawback']:.2f}** | 100% unrecovered refund loss = **₹{be['refund_sensitivity_night_cm_100pct_loss']:.2f}**.",
        "",
        "### City × Day/Night Unit Economics (Since Launch)",
        "",
        "| City | Window | Orders | AOV (₹) | Avg Fee (₹) | Net Rev (₹) | Rider (₹) | Store Cost (₹) | Var CM (₹) | CM/Ord (₹) | Total CM (₹) |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for _, r in ue_city.iterrows():
        md_lines.append(
            f"| {r['city']} | {r['day_night']} | {int(r['orders']):,} | {r['aov']:.2f} | {r['avg_delivery_fee']:.2f} | "
            f"{r['avg_net_revenue']:.2f} | {r['avg_rider_cost']:.2f} | {r['avg_night_store_cost']:.2f} | "
            f"{r['avg_variable_cm']:.2f} | {r['avg_contribution_margin']:.2f} | {r['total_cm']:,.2f} |"
        )

    md_lines += [
        "",
        "---",
        "",
        "## M3 · The 12 Business Questions (Exact Answers & SQLite SQL)",
        "",
        "| # | Question | Verified Answer |",
        "|---|---|---|",
    ]
    for _, r in q_df.iterrows():
        md_lines.append(f"| **{r['qid']}** | {r['question']} | {r['answer']} |")
    md_lines += ["", "### Full SQL Queries (`sql/03_business_questions.sql`)", ""]
    for _, r in q_df.iterrows():
        md_lines += [f"#### {r['qid']}: {r['question']}", "```sql", r["sql_query"], "```", ""]

    md_lines += [
        "---",
        "",
        "## M4 · Free-Delivery Experiment Readout",
        "",
        "![M4 Forest](figures/05_experiment_readout.png)",
        "![M4 Novelty](figures/06_experiment_novelty_weekly.png)",
        "",
        f"- **Randomization & SRM:** `{bal['n_free_delivery']:,}` free delivery ({bal['share_free_delivery_pct']:.2f}%) vs `{bal['n_control']:,}` control; **χ² = {bal['srm_chi2']}, p = {bal['srm_p_value']} (PASS)**; city mix **p = {bal['city_p_value']} (PASS)**; pre-launch day orders **p = {bal['pre_day_orders_per_user']['p_value']:.4f}**, GMV **p = {bal['pre_day_gmv_per_user']['p_value']:.4f}**, variable CM **p = {bal['pre_day_vcm_per_user']['p_value']:.4f}**.",
        f"- **Honest caveat:** Account tenure shows a small −3.0-day difference (253.6 vs 256.6 days, **p = {bal['tenure_days']['p_value']:.4f}**), likely a benign random fluctuation across 6 balance checks (1.1% diff); ANCOVA controlling for tenure does not alter any result.",
        f"- **Treatment integrity:** 100% of post-launch night control orders paid ₹25.00; 100% of free-delivery night orders paid ₹0.00; all day orders paid ₹15.00 (zero leakage).",
        f"- **Bootstrap 95% CI (Night Var CM/user):** [₹{ue_t['bootstrap_95ci_vcm_per_user'][0]:.2f}, ₹{ue_t['bootstrap_95ci_vcm_per_user'][1]:.2f}] (matches Welch t-test).",
        f"- **Novelty decay (W9 → W16):** Slope = **{nov['lift_slope_pct_per_week']:+.2f} pp/week (p = {nov['lift_slope_p_value']:.4f})**; W9–W10 avg = **+{nov['lift_pct_w9_w10_avg']:.2f}%** vs W15–W16 avg = **+{nov['lift_pct_w15_w16_avg']:.2f}%** (W16 = **−0.03%, p = 0.994**).",
        "",
        "| Week | Free Ord/User | Ctrl Ord/User | Lift % | p-value | Var CM Diff/User (₹) |",
        "|---:|---:|---:|---:|---:|---:|",
    ]
    for _, r in exp_w.iterrows():
        md_lines.append(f"| W{int(r['week_num'])} | {r['trt_orders_per_user']:.5f} | {r['ctrl_orders_per_user']:.5f} | {r['lift_pct']:+.2f}% | {r['p_value']:.2e} | {r['vcm_diff_per_user']:+.2f} |")

    md_lines += [
        "",
        "---",
        "",
        "## M5 · Interactive Dashboard & M6 · CFO Memo",
        "",
        "- **Streamlit Dashboard (`app.py`):** 8 tabs covering Overview & Store Drill-Down, Unit Economics & What-If CFO Turnaround Simulator, Experiment Readout, Data Quality Audit, 12 Questions & SQL, CFO Memo PDF download, Bonus Halo & Forecast, and live offline **Ask the Data** NL-to-SQL chat.",
        "- **1-Page CFO Memo:** See `reports/CFO_Memo.pdf` and `reports/CFO_Memo.md`.",
        "",
        "---",
        "",
        "## M7 · AI Judgment (Specific & Honest)",
        "",
        "### Where AI Helped",
        "- Rapidly scaffolded raw CSV/JSON profiling, canonical SQLite cleaning scripts, exact Welch/z-test/CUPED/bootstrap/HC3 OLS/Holt-Winters pipelines, high-DPI Matplotlib visuals, ReportLab PDF layouts, and the 8-tab Streamlit app.",
        "",
        "### How Every Output Was Checked",
        "- **Automated `pytest` suite (`tests/test_pipeline.py`):** Verifies raw-to-clean row conservation (`340,249 = 3,702 + 900 + 10,005 + 8,661 + 316,981`), zero residual city mismatches/orphans/discount>GMV, exact margin identity against `store_nights`, and SQLite vs. Pandas parity on all 12 questions.",
        "- **External sanity check for UTC→IST:** Verified 100.00% agreement between converted IST hour and `promised_minutes` (`8,964/8,964` night = 15m; `43,973/43,973` day = 10m).",
        "- **Environment pivot:** On Windows Smart App Control, `duckdb-2.0.1` and `statsmodels.tsa.statespace` compiled DLLs were blocked; instead of ignoring the error, we migrated cleanly to Python built-in SQLite + pure NumPy/SciPy HC3 OLS & Holt-Winters with verified numerical precision.",
        "",
        "### Concrete Places Where a Naive / First-Pass AI Approach Was Wrong",
        "1. **Naive `SELECT DISTINCT *` / exact dedup:** Initially misses **2,569 of 3,702 duplicates** that differ only in city spelling (`Bangalore` vs `Bengaluru`) or timezone (`legacy_pos` UTC vs `app` IST). Catching `non_exact_oid_dups_count = 2,569` in `audit_raw.py` led to canonicalizing first, then deduplicating by `order_id` (0 conflicts remain).",
        "2. **Timestamping refunds by the refund row itself:** Every refund fires **exactly 6 hours later**, so naive dating flips **4,303 refunds across Day/Night** and **33 across the Launch boundary**, corrupting Q9 Refund Rate. Fixing it required joining `REPLACE(order_id,'-R','')` back to the original delivered order.",
        "3. **Declaring the A/B test a 'win' on pooled 8-week lift (+14.86%, p=1.66e−10):** Pooling masked a complete **novelty collapse (−4.26 pp/wk)** down to **−0.03% (p=0.994)** in Week 16 — the exact opposite of a durable growth lever!",
        "4. **Declaring Mumbai profitable using blended 40.1 ord/store-night:** Blended volume includes the temporary free-delivery lift; using **control-only** scaled volume showed Mumbai is actually **−₹9,080** at 4 stores without the subsidy (break-even/positive only at W16 velocity or 3 stores).",
        "",
        "---",
        "",
        "## Bonus Analyses (+30 Points)",
        "",
        "![Bonus Halo and Forecast](figures/07_halo_and_forecast.png)",
        "",
        "### Bonus 1 — Do Night Users Order More During the Day Too?",
        f"- **Naive post-launch diff:** `{halo['naive_post_day_orders']['diff']:+.3f}` orders (p = `{halo['naive_post_day_orders']['p_value']:.3f}`, n.s.)",
        f"- **Obs. Difference-in-Differences (`Post − Pre`):** `{halo['did_delta_day_orders']['diff']:+.3f}` orders (p = `{halo['did_delta_day_orders']['p_value']:.3f}`, n.s.)",
        f"- **ANCOVA (controlling pre-day, city, tenure, HC3 SE):** `{halo['ancova_coef_is_night_user']:+.3f}` orders (p = `{halo['ancova_p_value']:.3f}`, n.s.)",
        f"- **Causal ITT (`free_delivery` vs `control` on `Δ day orders`):** `{halo['itt_delta_day_orders_coef']:+.3f}` orders (p = `{halo['itt_delta_day_orders_p']:.3f}`, n.s.)",
        "- **Conclusion:** **No statistically significant daytime habit/halo effect.**",
        "",
        "### Bonus 2 — 4-Week Night Demand Forecast (W17–W20: 23 Nov – 20 Dec 2026)",
        f"- **Best Model (14-day holdout W15–W16):** **{fc_s['best_model']}** (MAE = {fc_bt.iloc[0]['mae']}, RMSE = {fc_bt.iloc[0]['rmse']}, MAPE = **{fc_bt.iloc[0]['mape_pct']}%**, Bias = {fc_bt.iloc[0]['total_bias_pct']:+}%).",
        f"- **Total Projected Orders:** **{fc_s['total_forecast_4w_w17_w20']:,.0f}** (95% PI: [{fc_s['ci_95_total_4w'][0]:,.0f}, {fc_s['ci_95_total_4w'][1]:,.0f}]) vs. {fc_s['total_actual_last_4w_w13_w16']:,} in W13–W16.",
        f"- **4-Week Projected Night CM:** Status quo = **₹{fc_s['projected_cm_4w_status_quo']:,.0f}** | End free delivery = **₹{fc_s['projected_cm_4w_end_free_delivery']:,.0f}**.",
        "",
        "### Bonus 3 — 'Ask the Data' Chat",
        "- Implemented directly in **Tab 8 of `app.py`** via `src/nl_to_sql.py` (offline natural-language-to-SQL engine + read-only custom SQL executor with DDL/DML guards and automatic Plotly visualizations).",
        "",
        "---",
        "",
        "## Walkthrough Prep Notes",
        "1. **A cleaning decision:** Walk through canonical deduplication (3,702 vs 1,133 exact) OR UTC→IST proven via `promised_minutes` (17,710 flips) OR 6-hour refund lag (4,303 Day/Night flips).",
        "2. **How we computed margin:** `0.22 × (GMV − discount) + delivery_fee − rider_cost(hour) − ₹7 packaging − ₹2,300/store-night` (via `CROSS JOIN` grid of 16 × 56 = 896 store-nights), plus refund sensitivity (−₹21.52 → −₹24.36 → −₹34.44).",
        "3. **Whether the experiment result could be wrong:** Highlight (a) novelty decay (+36.6% → −0.03% in W16), (b) benign −3.0d tenure imbalance (p=0.0088), (c) SUTVA/network spillovers (shared riders/dark stores within cities could dampen control SLA slightly during W9–W10 demand spikes), and (d) conditional metric selection bias for AOV and repeat|converted.",
    ]
    (REPORTS / "Full_Analysis_Report.md").write_text("\n".join(md_lines), encoding="utf-8")

    # 2. Multi-page PDF Full Report
    pdf_path = REPORTS / "Full_Analysis_Report.pdf"
    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        leftMargin=1.4 * cm,
        rightMargin=1.4 * cm,
        topMargin=1.3 * cm,
        bottomMargin=1.3 * cm,
        title="Zippto Night Owl v1.1 — Full Analysis Report",
    )
    W = A4[0] - 2.8 * cm

    s_cover_k = ParagraphStyle("ck", fontName="DVB", fontSize=10, textColor=TEAL, alignment=TA_CENTER, spaceAfter=8)
    s_cover_t = ParagraphStyle("ct", fontName="DVB", fontSize=24, textColor=NAVY, alignment=TA_CENTER, leading=30, spaceAfter=10)
    s_cover_s = ParagraphStyle("cs", fontName="DV", fontSize=11, textColor=SLATE, alignment=TA_CENTER, leading=16, spaceAfter=18)
    s_h1 = ParagraphStyle("h1", fontName="DVB", fontSize=14, textColor=NAVY, spaceBefore=10, spaceAfter=4, leading=17)
    s_h2 = ParagraphStyle("h2", fontName="DVB", fontSize=10.5, textColor=INDIGO, spaceBefore=8, spaceAfter=3, leading=13)
    s_p = ParagraphStyle("p", fontName="DV", fontSize=8.7, textColor=colors.HexColor("#1E293B"), leading=12.2, spaceAfter=4.5)
    s_b = ParagraphStyle("b", fontName="DV", fontSize=8.5, textColor=colors.HexColor("#1E293B"), leading=11.8, leftIndent=11, bulletIndent=3, spaceAfter=2.5)
    s_th = ParagraphStyle("th", fontName="DVB", fontSize=7.2, textColor=colors.white, leading=9.2)
    s_td = ParagraphStyle("td", fontName="DV", fontSize=7.0, textColor=colors.HexColor("#1E293B"), leading=9.2)
    s_code = ParagraphStyle("cd", fontName="DVM", fontSize=6.1, textColor=colors.HexColor("#0F172A"), leading=7.8, backColor=LIGHT_BG, leftIndent=4, rightIndent=4, spaceBefore=2, spaceAfter=4)

    def footer(canvas, doc_):
        canvas.saveState()
        canvas.setFont("DV", 7.2)
        canvas.setFillColor(SLATE)
        canvas.drawString(1.4 * cm, 0.7 * cm, "Zippto Night Owl v1.1 — Data Analytics Submission")
        canvas.drawRightString(A4[0] - 1.4 * cm, 0.7 * cm, f"Page {doc_.page}")
        canvas.restoreState()

    story = []
    # Cover Page
    story.append(Spacer(1, 3.2 * cm))
    story.append(Paragraph("INDIA AI OPEN · ROUND 2 · DATA ANALYST (BUILD)", s_cover_k))
    story.append(Paragraph("Zippto Night Owl (v1.1)<br/>Analytics & CFO Decision Report", s_cover_t))
    story.append(Paragraph("Settling whether midnight-to-4 AM delivery burns cash or builds a habit —<br/>340,249 raw order rows · 316,981 cleaned delivered orders · 42,000 randomized users · 4 cities", s_cover_s))
    story.append(HRFlowable(width="55%", thickness=2, color=TEAL, spaceAfter=18, hAlign="CENTER"))

    cov_box = Table(
        [[Paragraph(
            "<b>RECOMMENDED DECISION</b><br/><br/>"
            "<b>KEEP</b> Night Owl in Bengaluru & Mumbai &nbsp;·&nbsp; <b>END</b> ₹0 free night delivery immediately (restore ₹25) &nbsp;·&nbsp; "
            "<b>CONSOLIDATE</b> Gurugram & Hyderabad (4 → 2 night stores each)<br/><br/>"
            "Conservative 8-week turnaround: <b>−₹6,31,513 → +₹27,209</b> (~<b>+₹42.8 lakh / year</b>)",
            ParagraphStyle("cbx", fontName="DV", fontSize=10, textColor=colors.white, alignment=TA_CENTER, leading=15),
        )]],
        colWidths=[W * 0.90],
    )
    cov_box.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), NAVY),
        ("BOX", (0, 0), (-1, -1), 1.5, TEAL),
        ("TOPPADDING", (0, 0), (-1, -1), 16),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 16),
        ("LEFTPADDING", (0, 0), (-1, -1), 14),
        ("RIGHTPADDING", (0, 0), (-1, -1), 14),
    ]))
    story.append(cov_box)
    story.append(Spacer(1, 2.2 * cm))
    story.append(Paragraph("<b>Contents:</b> &nbsp; M1 Data Quality · M2 Unit Economics · M3 12 Questions & SQL · M4 Experiment Readout & Novelty · M5 Dashboard · M6 CFO Memo · M7 AI Judgment · Bonus (Halo, 4-Week Forecast, Chat) · Walkthrough Prep", ParagraphStyle("toc", fontName="DV", fontSize=8.5, textColor=SLATE, alignment=TA_CENTER, leading=13)))
    story.append(Spacer(1, 1.0 * cm))
    story.append(Paragraph("Analysis strictly uses only the 9 original files inside <i>zippto_night_owl_v1.1.zip</i>.<br/>Date: 26 November 2026 &nbsp;|&nbsp; Reproducible SQLite + Python + pytest + Streamlit + GitHub Pages", ParagraphStyle("toc2", fontName="DVI", fontSize=8, textColor=SLATE, alignment=TA_CENTER)))
    story.append(PageBreak())

    # Dedicated M6 — Complete 1-Page CFO Decision Memorandum (so a single Report PDF link includes it!)
    story.append(Paragraph("M6 — 1-Page CFO Decision Memorandum", s_h1))
    story.append(HRFlowable(width="100%", thickness=1, color=INDIGO, spaceAfter=4))
    memo_verdict = Table(
        [[Paragraph(
            "<b>DECISION:</b> Keep Night Owl live in <b>Bengaluru & Mumbai</b> (4 stores each), <b>END free night delivery immediately</b> "
            "(restore ₹25 across all users), and <b>consolidate Gurugram & Hyderabad (4 → 2 night stores each)</b>. "
            "Conservative control-baseline turnaround (zero subsidy lift, 20% consolidation attrition): "
            "<b>−₹6,31,513 → +₹27,209 / 8 weeks (+₹6.59L swing, ~+₹42.8L/yr)</b>.",
            ParagraphStyle("mv2", fontName="DV", fontSize=8.0, textColor=NAVY, leading=10.6),
        )]],
        colWidths=[W],
    )
    memo_verdict.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), SOFT_GREEN),
        ("BOX", (0, 0), (-1, -1), 0.9, TEAL),
        ("LINEBEFORE", (0, 0), (0, -1), 3.5, TEAL),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(memo_verdict)
    story.append(Spacer(1, 4))

    mk_val = ParagraphStyle("mkv", fontName="DVB", fontSize=10.2, textColor=NAVY, alignment=TA_CENTER, leading=12)
    mk_lbl = ParagraphStyle("mkl", fontName="DV", fontSize=6.2, textColor=SLATE, alignment=TA_CENTER, leading=7.5)
    mkpis = [
        ("−₹21.52", "Night CM / Order\n(vs. +₹97.17 Day)"),
        ("−₹6.32L", "8-Week Night Loss\n(29,343 Orders)"),
        ("−0.03%", "W16 Free-Deliv Lift\n(p = 0.994 · Decayed)"),
        ("37.1 ord", "Break-Even / Store-Night\n(@ ₹25 Fee, ₹62 VCM)"),
        ("+₹42.8L/yr", "Est. Turnaround Swing\n(Conservative Scenario)"),
    ]
    mk_tbl = Table(
        [[Paragraph(v, mk_val) for v, _ in mkpis], [Paragraph(l.replace("\n", "<br/>"), mk_lbl) for _, l in mkpis]],
        colWidths=[W / 5.0] * 5,
    )
    mk_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG),
        ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
        ("TOPPADDING", (0, 0), (-1, 0), 4.5),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 1),
        ("TOPPADDING", (0, 1), (-1, 1), 1),
        ("BOTTOMPADDING", (0, 1), (-1, 1), 4),
    ]))
    story.append(mk_tbl)
    story.append(Spacer(1, 5))

    story.append(Paragraph("Three Pieces of Evidence", s_h2))
    story.append(Paragraph(
        "<b>1. Free night delivery is subsidy burn — its lift collapsed completely by Week 16.</b> "
        "Pooled 8-week A/B lift (n = 42,000; SRM p = 0.34) looks strong at <b>+14.86%</b> (0.7467 vs. 0.6501, p = 1.66e−10), "
        "but weekly tracking exposes <b>severe novelty decay (−4.26 pp/wk, p = 0.0022)</b>: +36.6% (W9) → +7.5% (W15, p = 0.062) → <b>−0.03% (W16, p = 0.994)</b>. "
        "Waiving ₹25 forfeited <b>₹3,93,850</b> (62% of losses), burning <b>−₹2,63,248</b> in incremental night variable CM (<b>−₹129.20/incremental order</b>) "
        "and lowering <b>total Day + Night variable CM by −₹7.47/user (95% CI [−₹13.77, −₹1.16], p = 0.020)</b>.", s_b, bulletText="•"
    ))
    story.append(Paragraph(
        "<b>2. Losses concentrate in low-density Hyderabad & Gurugram stores — not the entire channel.</b> "
        "Fixed night store cost (₹2,300 × 896 store-nights = <b>₹20.61L</b>) + ₹58 rider + ₹7 packaging sets break-even at <b>37.1 orders/store-night</b> at the ₹25 control fee (variable CM = +₹61.99/order). "
        "<b>Hyderabad (−₹52.14/ord, −₹2.64L)</b> and <b>Gurugram (−₹50.65/ord, −₹2.65L)</b> drive <b>83.8%</b> of total losses at 22.6–23.4 ord/store-night. "
        "At zero subsidy lift (control baseline), <b>Bengaluru (4 stores) is already +₹72,585 profitable</b>, and pausing 2 stores each in GGN/HYD slashes their loss by 92% (−₹4.32L → −₹0.36L).", s_b, bulletText="•"
    ))
    story.append(Paragraph(
        "<b>3. Sticky night cohort — zero daytime habit/halo effect.</b> "
        "<b>85.7%</b> of 8,968 night buyers repeated (<b>83.3%</b> even paying ₹25), with flat <b>31–34% weekly retention</b> W+1 to W+7. "
        "However, Growth's daytime halo thesis fails every test: naive diff = +0.002 ord (p = 0.96), DiD = <b>−0.053 (p = 0.089)</b>, ANCOVA = <b>−0.033 (p = 0.239)</b>, "
        "and causal ITT on Δ day orders = <b>+0.039 (p = 0.125)</b>. Night Owl must stand on its own P&amp;L.", s_b, bulletText="•"
    ))
    story.append(Spacer(1, 5))

    story.append(Paragraph("Conservative 8-Week City Turnaround Bridge (Control Baseline = Zero Free-Delivery Lift)", s_h2))
    mt_data = [
        [Paragraph(h, s_th) for h in ["City", "Orders", "Ord/SN", "Ctrl VCM", "Actual CM", "End Free (4s)", "Recommended Action", "Rec. CM (8w)"]],
        [Paragraph(x, s_td) for x in ["Bengaluru", "10,070", "45.0", "₹61.83", "−₹17,816", "+₹72,585", "Keep 4 stores @ ₹25", "+₹72,585"]],
        [Paragraph(x, s_td) for x in ["Mumbai", "8,973", "40.1", "₹61.93", "−₹84,422", "−₹9,080*", "Keep 4 stores @ ₹25", "−₹9,080*"]],
        [Paragraph(x, s_td) for x in ["Gurugram", "5,239", "23.4", "₹61.08", "−₹2,65,380", "−₹2,22,490", "Pause 2 → 2 stores (−20%)", "−₹23,432"]],
        [Paragraph(x, s_td) for x in ["Hyderabad", "5,061", "22.6", "₹63.28", "−₹2,63,896", "−₹2,09,280", "Pause 2 → 2 stores (−20%)", "−₹12,864"]],
        [Paragraph(f"<b>{x}</b>", s_td) for x in ["TOTAL", "29,343", "32.8", "₹61.99", "−₹6,31,513", "−₹3,68,265", "12 stores @ ₹25 fee", "+₹27,209"]],
    ]
    mt_tbl = Table(mt_data, colWidths=[W * f for f in [0.115, 0.09, 0.08, 0.095, 0.125, 0.13, 0.235, 0.13]])
    mt_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -2), [colors.white, LIGHT_BG]),
        ("BACKGROUND", (0, -1), (-1, -1), SOFT_BLUE),
        ("GRID", (0, 0), (-1, -1), 0.35, BORDER),
        ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
        ("ALIGN", (6, 1), (6, -1), "LEFT"),
        ("TOPPADDING", (0, 0), (-1, -1), 3.4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.4),
    ]))
    story.append(mt_tbl)
    story.append(Paragraph("*At W16 steady-state velocity Mumbai earns +₹35,255/8 wks under 4 stores; testing a ₹30–₹35 fee or 3 stores turns it strongly positive.", ParagraphStyle("mfn", fontName="DVI", fontSize=6.7, textColor=SLATE, spaceBefore=2, spaceAfter=6)))

    story.append(Paragraph("Key Risks, Mitigations & 30/60/90-Day Action Plan", s_h2))
    mr_data = [
        [Paragraph("Risk", s_th), Paragraph("Exposure / Evidence", s_th), Paragraph("Mitigation & Guardrail", s_th)],
        [Paragraph("<b>SLA degradation</b>", s_td), Paragraph("Pausing 2 stores each in GGN/HYD widens radius (current SLA: 80.3% vs 15m).", s_td), Paragraph("Retain top-2 dense stores per city; widen night promise 15→18–20m only if SLA &lt;75%.", s_td)],
        [Paragraph("<b>Consolidation churn</b>", s_td), Paragraph("If demand drops &gt;20%, remaining stores slip below 37.1 ord/store-night.", s_td), Paragraph("Monitor weekly vs 14,132-ord W17–W20 forecast (MAPE 2.85%); review if &lt;35 ord/SN.", s_td)],
        [Paragraph("<b>Refund / COGS loss</b>", s_td), Paragraph("Night refund rate is 2.72% vs 1.81% day. Worst-case 100% loss = −₹34.44/ord.", s_td), Paragraph("Audit night spoilage & cap promo misuse; track category recovery before scaling.", s_td)],
        [Paragraph("<b>Experiment caveat</b>", s_td), Paragraph("Benign −3.0d tenure imbalance (p=0.009); 8-week observation horizon.", s_td), Paragraph("Hold out 10% monitor cohort for 4 weeks post-sunset to confirm zero backlash churn.", s_td)],
    ]
    mr_tbl = Table(mr_data, colWidths=[W * 0.18, W * 0.39, W * 0.43])
    mr_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), INDIGO),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ("GRID", (0, 0), (-1, -1), 0.35, BORDER),
        ("TOPPADDING", (0, 0), (-1, -1), 3.2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.2),
    ]))
    story.append(mr_tbl)
    story.append(Spacer(1, 6))
    mp_tbl = Table(
        [[
            Paragraph("<b>Week 17 (Immediate):</b> Sunset ₹0 waiver & restore ₹25 fee for all users (~₹49k/wk immediate savings).", s_td),
            Paragraph("<b>Weeks 17–20 (Pilot):</b> Pause 2 stores each in GGN & HYD; track SLA & orders/SN vs 14,132 forecast.", s_td),
            Paragraph("<b>Days 60–90 (Scale):</b> Test ₹30–₹35 fee or ₹350 min cart (night AOV ₹475 vs ₹575 day) before expanding.", s_td),
        ]],
        colWidths=[W / 3.0] * 3,
    )
    mp_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), SOFT_BLUE),
        ("BOX", (0, 0), (-1, -1), 0.6, INDIGO),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(mp_tbl)
    story.append(Spacer(1, 8))
    story.append(Paragraph("<i>Standalone 1-page copy also available as reports/CFO_Memo.pdf. Interactive dashboard: https://spandanagowda11.github.io/Zipto/</i>", ParagraphStyle("mfoot", fontName="DVI", fontSize=7.2, textColor=SLATE, alignment=TA_CENTER)))
    story.append(PageBreak())

    # M1 Data Quality
    story.append(Paragraph("1. M1 — Data Quality Audit & Cleaning Pipeline", s_h1))
    story.append(HRFlowable(width="100%", thickness=1, color=INDIGO, spaceAfter=5))
    story.append(Paragraph(
        "Every raw file in <b>data/raw/</b> was left unmodified and ingested into SQLite (<b>zippto.db</b>). "
        "Row conservation holds exactly: <b>340,249 raw − 3,702 duplicates − 900 test − 10,005 refunds − 8,661 cancelled = 316,981 clean delivered orders</b>. "
        "After cleaning: 0 duplicate IDs, 0 city-store mismatches, 0 orphan customers, 0 discount&gt;GMV anomalies, and 100.00% UTC→IST alignment against <i>promised_minutes</i>.", s_p
    ))
    story.append(Image(str(FIG / "01_data_quality_waterfall.png"), width=W, height=6.6 * cm, kind="proportional"))
    story.append(Spacer(1, 4))
    dq_tdata = [[Paragraph(h, s_th) for h in ["ID", "Issue", "Rows", "Before → After", "Fix & Impact"]]]
    for _, r in dq.iterrows():
        dq_tdata.append([
            Paragraph(str(r["issue_id"]), s_td),
            Paragraph(str(r["issue"]), s_td),
            Paragraph(f"{int(r['rows_affected_raw']):,}", s_td),
            Paragraph(f"{int(r['rows_before']):,} → {int(r['rows_after']):,}", s_td),
            Paragraph(str(r["impact_metric"]), s_td),
        ])
    dq_tbl = Table(dq_tdata, colWidths=[W * f for f in [0.07, 0.30, 0.10, 0.18, 0.35]])
    dq_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ("GRID", (0, 0), (-1, -1), 0.35, BORDER),
        ("TOPPADDING", (0, 0), (-1, -1), 3.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story.append(dq_tbl)
    story.append(PageBreak())

    # M2 Unit Economics
    story.append(Paragraph("2. M2 — Unit Economics (Night vs Day, City, Hour Band & Stores)", s_h1))
    story.append(HRFlowable(width="100%", thickness=1, color=INDIGO, spaceAfter=5))
    story.append(Paragraph(
        "<b>Are night orders margin-positive? No.</b> Under exact <i>cost_sheet.json</i> rules (Net Rev = 22% × (GMV − discount) + delivery fee; "
        "fixed ₹2,300/store-night across 896 store-nights = ₹20,60,800), Night orders earn <b>−₹21.52/order</b> vs. <b>+₹97.17/order</b> by day. "
        "At the ₹25 control fee (variable CM = +₹61.99/order), break-even requires <b>37.1 orders/store-night</b> (vs. 47.2 blended, 61.7 at ₹0 fee).", s_p
    ))
    story.append(Image(str(FIG / "02_margin_waterfall_night_vs_day.png"), width=W, height=6.4 * cm, kind="proportional"))
    story.append(Spacer(1, 3))
    story.append(Image(str(FIG / "03_margin_by_city_and_hourband.png"), width=W, height=6.2 * cm, kind="proportional"))
    story.append(Spacer(1, 3))
    ue_tdata = [[Paragraph(h, s_th) for h in ["City", "Win", "Orders", "AOV", "Fee", "Net Rev", "Rider", "Store", "Var CM", "CM/Ord", "Total CM"]]]
    for _, r in ue_city.iterrows():
        ue_tdata.append([Paragraph(str(x), s_td) for x in [
            r["city"], r["day_night"], f"{int(r['orders']):,}", f"₹{r['aov']:.1f}", f"₹{r['avg_delivery_fee']:.1f}",
            f"₹{r['avg_net_revenue']:.1f}", f"₹{r['avg_rider_cost']:.1f}", f"₹{r['avg_night_store_cost']:.1f}",
            f"₹{r['avg_variable_cm']:.1f}", f"₹{r['avg_contribution_margin']:.1f}", f"₹{r['total_cm']:,.0f}"
        ]])
    ue_tbl = Table(ue_tdata, colWidths=[W * f for f in [0.11, 0.06, 0.08, 0.08, 0.07, 0.085, 0.07, 0.075, 0.085, 0.09, 0.195]])
    ue_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ("GRID", (0, 0), (-1, -1), 0.35, BORDER),
        ("ALIGN", (2, 1), (-1, -1), "RIGHT"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(ue_tbl)
    story.append(Spacer(1, 4))
    story.append(Paragraph(
        f"<b>Refund sensitivity (Night CM/order):</b> Base <i>cost_sheet.json</i> = <b>₹{be['refund_sensitivity_night_cm_base']:.2f}</b> · "
        f"22% margin clawback = <b>₹{be['refund_sensitivity_night_cm_22pct_clawback']:.2f}</b> · "
        f"100% unrecovered COGS = <b>₹{be['refund_sensitivity_night_cm_100pct_loss']:.2f}</b>.", s_p
    ))
    story.append(Image(str(FIG / "04_store_night_utilization_vs_cm.png"), width=W * 0.94, height=6.6 * cm, kind="proportional"))
    story.append(Spacer(1, 5))
    story.append(Paragraph("All 16 Night-Enabled Dark Stores — Performance Ranked Worst to Best (W9–W16)", s_h2))
    st_df = pd.read_csv(PROC / "unit_economics_store.csv")
    st_tdata = [[Paragraph(h, s_th) for h in ["Store ID", "City", "Orders", "Ord / Night", "AOV (₹)", "Var CM/Ord", "Store Cost/Ord", "CM/Ord", "Total CM (₹)", "SLA %"]]]
    for _, r in st_df.iterrows():
        st_tdata.append([Paragraph(str(x), s_td) for x in [
            r["store_id"], r["city"], f"{int(r['night_orders']):,}", f"{r['orders_per_store_night']:.1f}",
            f"₹{r['aov']:.1f}", f"₹{r['avg_variable_cm']:.1f}", f"₹{r['avg_store_cost_per_order']:.1f}",
            f"₹{r['avg_cm_per_order']:.1f}", f"₹{r['total_cm']:,.0f}", f"{r['on_time_pct']:.1f}%"
        ]])
    st_tbl = Table(st_tdata, colWidths=[W * f for f in [0.10, 0.12, 0.08, 0.10, 0.09, 0.10, 0.11, 0.09, 0.13, 0.08]])
    st_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ("GRID", (0, 0), (-1, -1), 0.35, BORDER),
        ("ALIGN", (2, 1), (-1, -1), "RIGHT"),
        ("TOPPADDING", (0, 0), (-1, -1), 3.0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.0),
    ]))
    story.append(st_tbl)
    story.append(PageBreak())

    # M3 12 Questions
    story.append(Paragraph("3. M3 — Answer Table: All 12 Mandatory Business Questions", s_h1))
    story.append(HRFlowable(width="100%", thickness=1, color=INDIGO, spaceAfter=5))
    qt_data = [[Paragraph(h, s_th) for h in ["#", "Business Question", "Verified Answer (SQLite SQL)"]]]
    for _, r in q_df.iterrows():
        qt_data.append([Paragraph(f"<b>{r['qid']}</b>", s_td), Paragraph(str(r["question"]), s_td), Paragraph(str(r["answer"]), s_td)])
    qt_tbl = Table(qt_data, colWidths=[W * 0.06, W * 0.44, W * 0.50])
    qt_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ("GRID", (0, 0), (-1, -1), 0.35, BORDER),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story.append(qt_tbl)
    story.append(Spacer(1, 6))
    story.append(Paragraph("Exact SQLite SQL Queries (excerpt — full file in sql/03_business_questions.sql)", s_h2))
    for _, r in q_df.iterrows():
        q_txt = r["sql_query"].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br/>").replace(" ", "&nbsp;")
        story.append(KeepTogether([
            Paragraph(f"<b>{r['qid']}:</b> {r['question']}", ParagraphStyle("qlh", fontName="DVB", fontSize=7.1, textColor=INDIGO, spaceBefore=3, spaceAfter=1)),
            Paragraph(q_txt, s_code),
        ]))
    story.append(PageBreak())

    # M4 Experiment Readout
    story.append(Paragraph("4. M4 — Free-Delivery Experiment Readout & Novelty Analysis", s_h1))
    story.append(HRFlowable(width="100%", thickness=1, color=INDIGO, spaceAfter=5))
    story.append(Paragraph(
        f"<b>Randomization & Balance:</b> 21,098 free delivery vs 20,902 control (50.23%; SRM χ² = {bal['srm_chi2']}, p = {bal['srm_p_value']}). "
        f"City mix p = {bal['city_p_value']}; pre-launch day orders p = {bal['pre_day_orders_per_user']['p_value']:.4f}; pre-launch GMV p = {bal['pre_day_gmv_per_user']['p_value']:.4f}; "
        f"pre-launch variable CM p = {bal['pre_day_vcm_per_user']['p_value']:.4f}. Minor tenure imbalance: −3.0d (p = {bal['tenure_days']['p_value']:.4f}, 1.1%). "
        "Zero fee leakage (100% control night = ₹25; 100% free-delivery night = ₹0; all day = ₹15).", s_p
    ))
    story.append(Image(str(FIG / "05_experiment_readout.png"), width=W, height=6.4 * cm, kind="proportional"))
    story.append(Spacer(1, 3))
    story.append(Image(str(FIG / "06_experiment_novelty_weekly.png"), width=W * 0.96, height=7.4 * cm, kind="proportional"))
    story.append(Spacer(1, 4))
    er_data = [[Paragraph(h, s_th) for h in ["Metric", "Free Deliv", "Control", "Diff", "Lift %", "p-value"]]]
    for _, r in exp_r.iterrows():
        er_data.append([Paragraph(str(x), s_td) for x in [
            r["metric"], f"{r['free_delivery']:.4f}", f"{r['control']:.4f}", f"{r['abs_diff']:+.4f}",
            f"{r['rel_lift_pct']:+.2f}%", f"{r['p_value']:.2e}"
        ]])
    er_tbl = Table(er_data, colWidths=[W * f for f in [0.40, 0.12, 0.12, 0.12, 0.11, 0.13]])
    er_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ("GRID", (0, 0), (-1, -1), 0.35, BORDER),
        ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
        ("TOPPADDING", (0, 0), (-1, -1), 2.6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.6),
    ]))
    story.append(er_tbl)
    story.append(PageBreak())

    # Bonus + M7 AI Judgment + Walkthrough
    story.append(Paragraph("5. Bonus Analyses — Daytime Halo Effect & 4-Week Demand Forecast", s_h1))
    story.append(HRFlowable(width="100%", thickness=1, color=INDIGO, spaceAfter=5))
    story.append(Paragraph(
        f"<b>Bonus 1 (Daytime Halo / Habit):</b> Naive post-launch diff = <b>{halo['naive_post_day_orders']['diff']:+.3f} ord (p={halo['naive_post_day_orders']['p_value']:.3f})</b>; "
        f"Observational DiD = <b>{halo['did_delta_day_orders']['diff']:+.3f} (p={halo['did_delta_day_orders']['p_value']:.3f})</b>; "
        f"ANCOVA (city + tenure) = <b>{halo['ancova_coef_is_night_user']:+.3f} (p={halo['ancova_p_value']:.3f})</b>; "
        f"Causal ITT (free delivery → Δ day orders) = <b>{halo['itt_delta_day_orders_coef']:+.3f} (p={halo['itt_delta_day_orders_p']:.3f})</b>. "
        "Verdict: <b>No statistically significant daytime habit boost.</b>", s_p
    ))
    story.append(Paragraph(
        f"<b>Bonus 2 (4-Week Night Demand Forecast, W17–W20):</b> Walk-forward 14-day holdout selected <b>{fc_s['best_model']}</b> "
        f"(MAE {fc_bt.iloc[0]['mae']}, RMSE {fc_bt.iloc[0]['rmse']}, MAPE <b>{fc_bt.iloc[0]['mape_pct']}%</b>, bias {fc_bt.iloc[0]['total_bias_pct']:+}%). "
        f"Projected W17–W20 = <b>{fc_s['total_forecast_4w_w17_w20']:,.0f} orders</b> (95% PI: [{fc_s['ci_95_total_4w'][0]:,.0f}, {fc_s['ci_95_total_4w'][1]:,.0f}]). "
        f"4-week Night CM improves from <b>₹{fc_s['projected_cm_4w_status_quo']:,.0f}</b> (status quo) to <b>₹{fc_s['projected_cm_4w_end_free_delivery']:,.0f}</b> simply by ending free delivery.", s_p
    ))
    story.append(Image(str(FIG / "07_halo_and_forecast.png"), width=W, height=6.5 * cm, kind="proportional"))

    story.append(Spacer(1, 6))
    story.append(Paragraph("6. M7 — AI Judgment (Specific & Honest)", s_h1))
    story.append(HRFlowable(width="100%", thickness=1, color=INDIGO, spaceAfter=4))
    story.append(Paragraph("<b>Where AI helped:</b> Fast raw-data profiling, canonical SQL pipeline authoring, pure-NumPy/SciPy HC3 OLS & Holt-Winters implementations (after Windows Smart App Control blocked DuckDB 2.0.1 and statsmodels statespace DLLs), automated pytest verification, chart generation, PDF typesetting, and the interactive 8-tab Streamlit dashboard.", s_b, bulletText="•"))
    story.append(Paragraph("<b>How outputs were checked:</b> Automated pytest suite verifies row conservation (340,249 → 316,981), zero residual DQ defects, exact store-night margin identity, and SQLite-vs-Pandas equality across Q1–Q12. UTC→IST conversion was externally proven via promised_minutes (100.00% match across 52,937 post-launch UTC delivered orders).", s_b, bulletText="•"))
    story.append(Paragraph("<b>Concrete mistakes / naive traps caught & fixed:</b> (1) Exact <i>DISTINCT *</i> deduplication removes only 1,133 rows and misses 2,569 canonical duplicates differing in city spelling/UTC; (2) Dating refunds by refund timestamp flips 4,303 rows across Day/Night due to the exact 6-hour lag; (3) Reading the pooled +14.86% A/B lift as a 'win' misses the complete −4.26 pp/wk novelty decay to −0.03% in W16; (4) Judging Mumbai profitable at blended 40.1 ord/store-night missed that control-only scaled volume is −₹9,080 at 4 stores.", s_b, bulletText="•"))

    story.append(Spacer(1, 6))
    story.append(Paragraph("7. Walkthrough Prep — Key Defenses", s_h1))
    story.append(HRFlowable(width="100%", thickness=1, color=INDIGO, spaceAfter=4))
    story.append(Paragraph("<b>Cleaning decision:</b> Canonicalize city + convert UTC→IST (+05:30) <i>before</i> deduplicating on order_id (catches 3,702 vs 1,133; 0 conflicting pairs remain). Join refunds by stripped base order_id to preserve original Day/Night & launch cohort.", s_b, bulletText="•"))
    story.append(Paragraph("<b>Margin computation:</b> Net Rev = 0.22 × (GMV − discount) + fee; subtract hour-specific rider cost (₹58 night / ₹42 shoulder / ₹34 day), ₹7 packaging, and ₹2,300 fixed store-night cost via full 16×56 CROSS JOIN grid; report refund clawback sensitivities explicitly.", s_b, bulletText="•"))
    story.append(Paragraph("<b>Could the experiment be wrong?</b> Address novelty decay (+36.6% → −0.03%), benign 3-day tenure imbalance (p=0.009), potential city-level rider/store SUTVA spillover, and selection bias on conditional metrics (AOV, repeat | converted).", s_b, bulletText="•"))

    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    print(f"Built {pdf_path}")


def main() -> None:
    REPORTS.mkdir(parents=True, exist_ok=True)
    results = json.loads((PROC / "results_summary.json").read_text(encoding="utf-8"))
    write_cfo_memo_md(results)
    build_cfo_memo_pdf(results)
    build_full_report(results)


if __name__ == "__main__":
    main()
