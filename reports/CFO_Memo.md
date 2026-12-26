# CFO DECISION MEMORANDUM — ZIPPTO NIGHT OWL (00:00–04:00 IST)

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
