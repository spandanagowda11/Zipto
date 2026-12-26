# Zippto Night Owl (v1.1) — Complete Analytics & Decision Report

**India AI Open, Round 2 — Data Analyst (Build)**  
**Dataset:** Strictly the 9 original files inside `zippto_night_owl_v1.1.zip` (`orders.csv`, `customers.csv`, `stores.csv`, `riders.csv`, `experiment_assignment.csv`, `cost_sheet.json`, `cost_rider_by_hour.csv`, `questions.md`, `README.md`).  
**Period:** 16 complete weeks, 3 Aug – 22 Nov 2026 (W1–W8 pre-launch; W9–W16 post-launch since **28 Sep 2026, 00:00 IST**).

---

## Executive Summary & Headline Verdict

Zippto launched midnight-to-4 AM delivery (`Night`) across 4 cities (16 night-enabled dark stores) in Week 9 and ran a randomized 50/50 free-delivery fee waiver (₹0 vs. ₹25) on 42,000 users.

- **Recommendation:** **Keep Night Owl in Bengaluru & Mumbai, immediately end free night delivery (restore ₹25 fee), and consolidate Gurugram & Hyderabad from 4 → 2 night-enabled dark stores each.**
- **Financial Impact:** Swings 8-week Night CM from **−₹6,31,513** (−₹21.52/order) to **+₹27,209** under conservative control-baseline demand + 20% consolidation attrition (**+₹6.59 lakh / 8 weeks, ~+₹42.8 lakh/year**).
- **Why NOT shut down all nights?** 85.7% of night buyers repeat (83.3% even paying ₹25), cohort retention stays flat at 31–34%/week, and Bengaluru already makes **+₹72,585** at control volume.
- **Why NOT keep free delivery?** The +14.86% overall lift is **100% novelty decay** (+36.6% in W9 → **−0.03%, p=0.994 in W16**), while costing **₹129.20 per incremental order** and destroying **−₹7.47/user** in combined Day+Night variable CM (p=0.020).
- **Does Night build a daytime habit?** **No.** All four causal/quasi-causal tests (naive post-launch, DiD, ANCOVA, randomized ITT) show zero statistically significant daytime lift.

---

## M1 · Data Quality Audit (Before & After)

![M1 Data Quality](figures/01_data_quality_waterfall.png)

| ID | Issue | Rows Affected | Before | After | Fix & Verification |
|---|---|---:|---:|---:|---|
| DQ-1 | Mixed UTC & IST timestamps (legacy_pos ISO 'Z' vs app IST) | 102,224 | 340,249 | 340,249 | Converted 102,224 legacy_pos UTC timestamps (+05:30) to IST. Corrects 17,710 day/night misclassifications; 51,866/51,866 post-launch UTC delivered rows align 100% with promised_minutes (15m=night, 10m=day). |
| DQ-2 | Inconsistent city spellings, casing & trailing whitespace | 102,359 | 102,359 | 0 | Mapped BLR/Bangalore/bengaluru -> Bengaluru; Bombay/mumbai -> Mumbai; Gurgaon/gurugram -> Gurugram; Hyd/hyderabad -> Hyderabad. Verified 0 mismatches remain vs stores, riders, and customers tables. |
| DQ-3 | Duplicate order rows (exact + cross-system canonical duplicates) | 3,702 | 340,249 | 336,547 | Deduplicated by order_id after canonicalizing city & UTC->IST (0 pairs conflicted). Split: 1,133 exact, 1,022 city-spelling-only, 775 UTC/IST-only, 772 both city & UTC/IST. |
| DQ-4 | Internal QA/test orders (is_test=True, C_TEST_QA, ₹1 GMV) | 900 | 336,547 | 335,647 | Removed 900 unique test orders (917 raw incl. 17 dupes; 870 delivered + 30 cancelled). Eliminates all 171 discount>GMV anomalies and all 917 orphan customer_id rows. |
| DQ-5 | Refunds stored as negative GMV rows (status='REFUNDED', '-R' suffix) | 10,005 | 335,647 | 325,642 | Extracted 10,005 unique refund rows (123 duplicate refund rows removed in DQ-3), stripped '-R', negated GMV to positive refund_gmv, and LEFT JOINed onto original delivered orders. Exact 6h refund lag means 4,303 cross day/night and 33 cross launch boundary. |
| DQ-6 | Cancelled orders excluded from delivered KPIs | 8,661 | 325,642 | 316,981 | Isolated 8,661 unique non-test CANCELLED orders in clean_cancelled_orders so they do not distort delivered AOV, on-time %, or unit economics. |
| DQ-7 | Store-night fixed cost scaffolding (incl. 0-order store-nights) | 896 | 316,981 | 316,981 | Generated full 16 night-enabled stores × 56 post-launch nights = 896 store-nights via CROSS JOIN. Zero-order store-nights: 0 (min 10, max 66 orders/store-night). Preserves ₹2,300/night even under sparse filtered slices. |

### Row Conservation Equation
`340,249 raw rows − 3,702 duplicates − 900 unique test orders − 10,005 unique refund rows − 8,661 cancelled orders = 316,981 clean delivered orders`.

---

## M2 · Unit Economics (Margin Build-Up, City, Hour Band & Stores)

![M2 Waterfall](figures/02_margin_waterfall_night_vs_day.png)
![M2 City and Hour Band](figures/03_margin_by_city_and_hourband.png)
![M2 Stores](figures/04_store_night_utilization_vs_cm.png)

**Are night orders margin-positive?** **No — at the current blended mix, night orders lose −₹21.52/order** (variable CM = +₹48.71/order minus ₹70.23/order allocated fixed store cost across 896 store-nights), vs. **+₹97.17/order** during the day.

- **Total Fixed Night Store Cost:** 16 stores × 56 nights × ₹2,300 = **₹20,60,800** (min 10, max 66 orders/store-night; 0 zero-order store-nights, scaffolded structurally via `CROSS JOIN`).
- **Break-Even Orders / Store-Night:** Current blended mix (₹48.71 VCM) = **47.2** | At ₹25 fee (₹61.99 VCM) = **37.1** | At ₹0 fee (₹37.26 VCM) = **61.7**.
- **Refund Accounting Sensitivity (Night CM/order):** Base `cost_sheet.json` = **₹-21.52** | 22% margin clawback on refunded GMV = **₹-24.36** | 100% unrecovered refund loss = **₹-34.44**.

### City × Day/Night Unit Economics (Since Launch)

| City | Window | Orders | AOV (₹) | Avg Fee (₹) | Net Rev (₹) | Rider (₹) | Store Cost (₹) | Var CM (₹) | CM/Ord (₹) | Total CM (₹) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Hyderabad | Night | 5,061 | 478.21 | 11.89 | 114.65 | 58.00 | 101.80 | 49.65 | -52.14 | -263,896.17 |
| Gurugram | Night | 5,239 | 471.39 | 11.38 | 112.68 | 58.00 | 98.34 | 47.68 | -50.65 | -265,379.95 |
| Mumbai | Night | 8,973 | 472.94 | 11.33 | 113.01 | 58.00 | 57.42 | 48.01 | -9.41 | -84,421.58 |
| Bengaluru | Night | 10,070 | 477.32 | 11.75 | 114.39 | 58.00 | 51.16 | 49.39 | -1.77 | -17,815.72 |
| Bengaluru | Day | 48,679 | 574.42 | 15.00 | 138.80 | 34.81 | 0.00 | 96.98 | 96.98 | 4,721,095.36 |
| Hyderabad | Day | 25,581 | 575.15 | 15.00 | 138.94 | 34.80 | 0.00 | 97.14 | 97.14 | 2,484,849.01 |
| Mumbai | Day | 44,353 | 575.08 | 15.00 | 138.96 | 34.82 | 0.00 | 97.14 | 97.14 | 4,308,567.26 |
| Gurugram | Day | 25,770 | 577.50 | 15.00 | 139.44 | 34.81 | 0.00 | 97.63 | 97.63 | 2,515,802.12 |

---

## M3 · The 12 Business Questions (Exact Answers & SQLite SQL)

| # | Question | Verified Answer |
|---|---|---|
| **Q1** | How many delivered orders are there after cleaning (all 16 weeks)? | 316,981 delivered orders |
| **Q2** | Net GMV (GMV minus refunds) by city since launch, ranked. | #1 Bengaluru: ₹32,123,771.74 | #2 Mumbai: ₹29,164,027.49 | #3 Gurugram: ₹17,017,372.66 | #4 Hyderabad: ₹16,815,852.52 |
| **Q3** | Share of orders since launch that are night orders (%). | 16.89% (29,343 / 173,726) |
| **Q4** | Average order value (GMV) of night and day orders since launch. | Night: ₹475.08 | Day: ₹575.30 |
| **Q5** | On-time % (delivered within promised minutes) for night and day orders since launch. | Night: 80.31% | Day: 66.58% |
| **Q6** | Contribution margin per order for night and day orders since launch | Night: ₹-21.52/order | Day: ₹97.17/order |
| **Q7** | Which city has the most negative contribution margin per night order? | Hyderabad (₹-52.14/night order) |
| **Q8** | Night repeat rate: of customers with >=1 night order since launch, % placing >=2. | 85.72% (7,687 / 8,968) |
| **Q9** | Refund rate (refunded GMV as % of GMV) for night and day orders since launch. | Night: 2.72% | Day: 1.81% |
| **Q10** | How many duplicate order rows did you remove? | 3,702 duplicate rows removed (340,249 -> 336,547) |
| **Q11** | How many raw rows have timestamps stamped in UTC? | 102,224 raw UTC rows (legacy_pos; 17,710 flip Day/Night) |
| **Q12** | Experiment: night orders per assigned user in free_delivery vs control since launch, and % lift. | Free delivery: 0.7467 | Control: 0.6501 | Lift: +14.86% |

### Full SQL Queries (`sql/03_business_questions.sql`)

#### Q1: How many delivered orders are there after cleaning (all 16 weeks)?
```sql
SELECT COUNT(*) AS delivered_orders_all_16w
FROM clean_orders_enriched;
```

#### Q2: Net GMV (GMV minus refunds) by city since launch, ranked.
```sql
SELECT
    RANK() OVER (ORDER BY SUM(net_gmv) DESC) AS rank,
    city,
    COUNT(*) AS orders,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(SUM(refund_gmv), 2) AS refunded_gmv,
    ROUND(SUM(net_gmv), 2) AS net_gmv
FROM clean_orders_enriched
WHERE is_post_launch = 1
GROUP BY city
ORDER BY net_gmv DESC;
```

#### Q3: Share of orders since launch that are night orders (%).
```sql
SELECT
    SUM(is_night) AS night_orders,
    COUNT(*) AS total_orders,
    ROUND(100.0 * SUM(is_night) / COUNT(*), 4) AS night_order_share_pct
FROM clean_orders_enriched
WHERE is_post_launch = 1;
```

#### Q4: Average order value (GMV) of night and day orders since launch.
```sql
SELECT
    day_night,
    COUNT(*) AS orders,
    ROUND(SUM(gmv), 2) AS total_gmv,
    ROUND(AVG(gmv), 2) AS aov_gmv
FROM clean_orders_enriched
WHERE is_post_launch = 1
GROUP BY day_night
ORDER BY day_night DESC;
```

#### Q5: On-time % (delivered within promised minutes) for night and day orders since launch.
```sql
SELECT
    day_night,
    SUM(is_on_time) AS on_time_orders,
    COUNT(*) AS total_orders,
    ROUND(100.0 * AVG(is_on_time), 4) AS on_time_pct
FROM clean_orders_enriched
WHERE is_post_launch = 1
GROUP BY day_night
ORDER BY day_night DESC;
```

#### Q6: Contribution margin per order for night and day orders since launch
```sql
-- (net revenue after discounts, minus rider, packaging and night store cost,
-- including store-nights with no orders via store_nights CROSS JOIN).
WITH night_fixed AS (
    SELECT SUM(fixed_night_store_cost) AS total_fixed_night_store_cost
    FROM store_nights
),
agg AS (
    SELECT
        day_night,
        COUNT(*) AS orders,
        SUM(net_revenue) AS total_net_revenue,
        SUM(rider_cost) AS total_rider_cost,
        SUM(packaging_cost) AS total_packaging_cost,
        SUM(variable_cm) AS total_variable_cm
    FROM clean_orders_enriched
    WHERE is_post_launch = 1
    GROUP BY day_night
)
SELECT
    a.day_night,
    a.orders,
    ROUND(a.total_net_revenue / a.orders, 2) AS avg_net_revenue,
    ROUND(a.total_rider_cost / a.orders, 2) AS avg_rider_cost,
    ROUND(a.total_packaging_cost / a.orders, 2) AS avg_packaging_cost,
    ROUND(
        CASE WHEN a.day_night = 'Night'
             THEN nf.total_fixed_night_store_cost / a.orders
             ELSE 0.0
        END, 2
    ) AS avg_night_store_cost,
    ROUND(a.total_variable_cm / a.orders, 2) AS avg_variable_cm,
    ROUND(
        (a.total_variable_cm - CASE WHEN a.day_night = 'Night' THEN nf.total_fixed_night_store_cost ELSE 0.0 END) / a.orders,
        2
    ) AS contribution_margin_per_order,
    ROUND(
        a.total_variable_cm - CASE WHEN a.day_night = 'Night' THEN nf.total_fixed_night_store_cost ELSE 0.0 END,
        2
    ) AS total_contribution_margin
FROM agg a
CROSS JOIN night_fixed nf
ORDER BY a.day_night DESC;
```

#### Q7: Which city has the most negative contribution margin per night order?
```sql
WITH city_night_fixed AS (
    SELECT city, SUM(fixed_night_store_cost) AS fixed_night_cost
    FROM store_nights
    GROUP BY city
),
city_orders AS (
    SELECT
        city,
        COUNT(*) AS night_orders,
        SUM(variable_cm) AS total_variable_cm
    FROM clean_orders_enriched
    WHERE is_post_launch = 1 AND is_night = 1
    GROUP BY city
)
SELECT
    co.city,
    co.night_orders,
    ROUND(co.total_variable_cm / co.night_orders, 2) AS avg_variable_cm,
    ROUND(cnf.fixed_night_cost / co.night_orders, 2) AS avg_night_store_cost,
    ROUND((co.total_variable_cm - cnf.fixed_night_cost) / co.night_orders, 2) AS contribution_margin_per_night_order,
    ROUND(co.total_variable_cm - cnf.fixed_night_cost, 2) AS total_night_cm
FROM city_orders co
JOIN city_night_fixed cnf ON co.city = cnf.city
ORDER BY contribution_margin_per_night_order ASC;
```

#### Q8: Night repeat rate: of customers with >=1 night order since launch, % placing >=2.
```sql
WITH cust_night AS (
    SELECT customer_id, COUNT(*) AS night_order_cnt
    FROM clean_orders_enriched
    WHERE is_post_launch = 1 AND is_night = 1
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS night_customers,
    SUM(CASE WHEN night_order_cnt >= 2 THEN 1 ELSE 0 END) AS repeat_night_customers,
    ROUND(100.0 * SUM(CASE WHEN night_order_cnt >= 2 THEN 1 ELSE 0 END) / COUNT(*), 4) AS night_repeat_rate_pct
FROM cust_night;
```

#### Q9: Refund rate (refunded GMV as % of GMV) for night and day orders since launch.
```sql
SELECT
    day_night,
    ROUND(SUM(refund_gmv), 2) AS refunded_gmv,
    ROUND(SUM(gmv), 2) AS total_gmv,
    ROUND(100.0 * SUM(refund_gmv) / SUM(gmv), 4) AS refund_rate_pct,
    ROUND(100.0 * AVG(is_refunded), 4) AS refund_order_share_pct
FROM clean_orders_enriched
WHERE is_post_launch = 1
GROUP BY day_night
ORDER BY day_night DESC;
```

#### Q10: How many duplicate order rows did you remove?
```sql
SELECT
    (SELECT COUNT(*) FROM raw_orders) AS raw_rows,
    (SELECT COUNT(*) FROM stg_orders_dedup) AS dedup_rows,
    (SELECT COUNT(*) FROM raw_orders) - (SELECT COUNT(*) FROM stg_orders_dedup) AS duplicate_rows_removed;
```

#### Q11: How many raw rows have timestamps stamped in UTC?
```sql
SELECT
    COUNT(*) AS raw_utc_rows,
    SUM(CASE WHEN source_system = 'legacy_pos' THEN 1 ELSE 0 END) AS legacy_pos_rows,
    SUM(CASE WHEN (raw_hour < 4) != (CAST(strftime('%H', created_at_ist) AS INTEGER) < 4) THEN 1 ELSE 0 END) AS flipped_day_night_rows
FROM stg_orders_standardized
WHERE is_utc_raw = 1;
```

#### Q12: Experiment: night orders per assigned user in free_delivery vs control since launch, and % lift.
```sql
WITH assigned AS (
    SELECT experiment_group, COUNT(*) AS assigned_users
    FROM raw_experiment
    GROUP BY experiment_group
),
night_orders AS (
    SELECT experiment_group, COUNT(*) AS night_orders
    FROM clean_orders_enriched
    WHERE is_post_launch = 1 AND is_night = 1
    GROUP BY experiment_group
),
summary AS (
    SELECT
        a.experiment_group,
        a.assigned_users,
        COALESCE(n.night_orders, 0) AS night_orders,
        COALESCE(n.night_orders, 0) * 1.0 / a.assigned_users AS night_orders_per_user
    FROM assigned a
    LEFT JOIN night_orders n ON a.experiment_group = n.experiment_group
)
SELECT
    experiment_group,
    assigned_users,
    night_orders,
    ROUND(night_orders_per_user, 6) AS night_orders_per_user,
    ROUND(
        100.0 * (
            (SELECT night_orders_per_user FROM summary WHERE experiment_group = 'free_delivery')
            / (SELECT night_orders_per_user FROM summary WHERE experiment_group = 'control')
            - 1.0
        ),
        4
    ) AS lift_pct_free_vs_control
FROM summary
ORDER BY experiment_group;
```

---

## M4 · Free-Delivery Experiment Readout

![M4 Forest](figures/05_experiment_readout.png)
![M4 Novelty](figures/06_experiment_novelty_weekly.png)

- **Randomization & SRM:** `21,098` free delivery (50.23%) vs `20,902` control; **χ² = 0.9147, p = 0.3389 (PASS)**; city mix **p = 0.4925 (PASS)**; pre-launch day orders **p = 0.8257**, GMV **p = 0.5337**, variable CM **p = 0.4845**.
- **Honest caveat:** Account tenure shows a small −3.0-day difference (253.6 vs 256.6 days, **p = 0.0088**), likely a benign random fluctuation across 6 balance checks (1.1% diff); ANCOVA controlling for tenure does not alter any result.
- **Treatment integrity:** 100% of post-launch night control orders paid ₹25.00; 100% of free-delivery night orders paid ₹0.00; all day orders paid ₹15.00 (zero leakage).
- **Bootstrap 95% CI (Night Var CM/user):** [₹-14.15, ₹-10.83] (matches Welch t-test).
- **Novelty decay (W9 → W16):** Slope = **-4.26 pp/week (p = 0.0022)**; W9–W10 avg = **+31.88%** vs W15–W16 avg = **+3.72%** (W16 = **−0.03%, p = 0.994**).

| Week | Free Ord/User | Ctrl Ord/User | Lift % | p-value | Var CM Diff/User (₹) |
|---:|---:|---:|---:|---:|---:|
| W9 | 0.10840 | 0.07937 | +36.57% | 5.61e-17 | -0.77 |
| W10 | 0.10034 | 0.07889 | +27.19% | 1.31e-10 | -1.18 |
| W11 | 0.09536 | 0.08511 | +12.05% | 2.33e-03 | -1.76 |
| W12 | 0.09044 | 0.07904 | +14.42% | 3.79e-04 | -1.50 |
| W13 | 0.08830 | 0.08014 | +10.19% | 1.12e-02 | -1.65 |
| W14 | 0.09167 | 0.08148 | +12.51% | 1.75e-03 | -1.63 |
| W15 | 0.08797 | 0.08186 | +7.47% | 6.20e-02 | -1.83 |
| W16 | 0.08423 | 0.08425 | -0.03% | 9.94e-01 | -2.17 |

---

## M5 · Interactive Dashboard & M6 · CFO Memo

- **Streamlit Dashboard (`app.py`):** 8 tabs covering Overview & Store Drill-Down, Unit Economics & What-If CFO Turnaround Simulator, Experiment Readout, Data Quality Audit, 12 Questions & SQL, CFO Memo PDF download, Bonus Halo & Forecast, and live offline **Ask the Data** NL-to-SQL chat.
- **1-Page CFO Memo:** See `reports/CFO_Memo.pdf` and `reports/CFO_Memo.md`.

---

## M7 · AI Judgment (Specific & Honest)

### Where AI Helped
- Rapidly scaffolded raw CSV/JSON profiling, canonical SQLite cleaning scripts, exact Welch/z-test/CUPED/bootstrap/HC3 OLS/Holt-Winters pipelines, high-DPI Matplotlib visuals, ReportLab PDF layouts, and the 8-tab Streamlit app.

### How Every Output Was Checked
- **Automated `pytest` suite (`tests/test_pipeline.py`):** Verifies raw-to-clean row conservation (`340,249 = 3,702 + 900 + 10,005 + 8,661 + 316,981`), zero residual city mismatches/orphans/discount>GMV, exact margin identity against `store_nights`, and SQLite vs. Pandas parity on all 12 questions.
- **External sanity check for UTC→IST:** Verified 100.00% agreement between converted IST hour and `promised_minutes` (`8,964/8,964` night = 15m; `43,973/43,973` day = 10m).
- **Environment pivot:** On Windows Smart App Control, `duckdb-2.0.1` and `statsmodels.tsa.statespace` compiled DLLs were blocked; instead of ignoring the error, we migrated cleanly to Python built-in SQLite + pure NumPy/SciPy HC3 OLS & Holt-Winters with verified numerical precision.

### Concrete Places Where a Naive / First-Pass AI Approach Was Wrong
1. **Naive `SELECT DISTINCT *` / exact dedup:** Initially misses **2,569 of 3,702 duplicates** that differ only in city spelling (`Bangalore` vs `Bengaluru`) or timezone (`legacy_pos` UTC vs `app` IST). Catching `non_exact_oid_dups_count = 2,569` in `audit_raw.py` led to canonicalizing first, then deduplicating by `order_id` (0 conflicts remain).
2. **Timestamping refunds by the refund row itself:** Every refund fires **exactly 6 hours later**, so naive dating flips **4,303 refunds across Day/Night** and **33 across the Launch boundary**, corrupting Q9 Refund Rate. Fixing it required joining `REPLACE(order_id,'-R','')` back to the original delivered order.
3. **Declaring the A/B test a 'win' on pooled 8-week lift (+14.86%, p=1.66e−10):** Pooling masked a complete **novelty collapse (−4.26 pp/wk)** down to **−0.03% (p=0.994)** in Week 16 — the exact opposite of a durable growth lever!
4. **Declaring Mumbai profitable using blended 40.1 ord/store-night:** Blended volume includes the temporary free-delivery lift; using **control-only** scaled volume showed Mumbai is actually **−₹9,080** at 4 stores without the subsidy (break-even/positive only at W16 velocity or 3 stores).

---

## Bonus Analyses (+30 Points)

![Bonus Halo and Forecast](figures/07_halo_and_forecast.png)

### Bonus 1 — Do Night Users Order More During the Day Too?
- **Naive post-launch diff:** `+0.002` orders (p = `0.960`, n.s.)
- **Obs. Difference-in-Differences (`Post − Pre`):** `-0.053` orders (p = `0.089`, n.s.)
- **ANCOVA (controlling pre-day, city, tenure, HC3 SE):** `-0.033` orders (p = `0.239`, n.s.)
- **Causal ITT (`free_delivery` vs `control` on `Δ day orders`):** `+0.039` orders (p = `0.125`, n.s.)
- **Conclusion:** **No statistically significant daytime habit/halo effect.**

### Bonus 2 — 4-Week Night Demand Forecast (W17–W20: 23 Nov – 20 Dec 2026)
- **Best Model (14-day holdout W15–W16):** **Holt-Winters (Add Trend + Weekly)** (MAE = 14.15, RMSE = 20.15, MAPE = **2.85%**, Bias = +0.25%).
- **Total Projected Orders:** **14,132** (95% PI: [11,905, 16,358]) vs. 14,280 in W13–W16.
- **4-Week Projected Night CM:** Status quo = **₹-342,055** | End free delivery = **₹-215,275**.

### Bonus 3 — 'Ask the Data' Chat
- Implemented directly in **Tab 8 of `app.py`** via `src/nl_to_sql.py` (offline natural-language-to-SQL engine + read-only custom SQL executor with DDL/DML guards and automatic Plotly visualizations).

---

## Walkthrough Prep Notes
1. **A cleaning decision:** Walk through canonical deduplication (3,702 vs 1,133 exact) OR UTC→IST proven via `promised_minutes` (17,710 flips) OR 6-hour refund lag (4,303 Day/Night flips).
2. **How we computed margin:** `0.22 × (GMV − discount) + delivery_fee − rider_cost(hour) − ₹7 packaging − ₹2,300/store-night` (via `CROSS JOIN` grid of 16 × 56 = 896 store-nights), plus refund sensitivity (−₹21.52 → −₹24.36 → −₹34.44).
3. **Whether the experiment result could be wrong:** Highlight (a) novelty decay (+36.6% → −0.03% in W16), (b) benign −3.0d tenure imbalance (p=0.0088), (c) SUTVA/network spillovers (shared riders/dark stores within cities could dampen control SLA slightly during W9–W10 demand spikes), and (d) conditional metric selection bias for AOV and repeat|converted.