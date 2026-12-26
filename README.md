# Zippto Night Owl (v1.1) — Analytics & CFO Decision Suite

> **Settling whether midnight-to-4 AM delivery (`00:00–04:00 IST`) burns cash or builds a habit — using strictly the 9 original files inside `zippto_night_owl_v1.1.zip`.**

🚀 **Live Interactive Dashboard (GitHub Pages):** [https://spandanagowda11.github.io/Zipto/](https://spandanagowda11.github.io/Zipto/)  
📄 **1-Page CFO Memo (PDF):** [reports/CFO_Memo.pdf](reports/CFO_Memo.pdf) · **Full Report (PDF):** [reports/Full_Analysis_Report.pdf](reports/Full_Analysis_Report.pdf)

![Margin Waterfall](reports/figures/02_margin_waterfall_night_vs_day.png)

## Headline Verdict

**Restructure — Do Not Shut Down Nights, and Do Not Subsidize Them.**

1. **End free night delivery immediately** (restore ₹25 across all users): the pooled 8-week A/B lift (`+14.86%`, `p = 1.66e-10`) is **100% novelty decay** (`+36.6%` W9 → **`−0.03%`, `p = 0.994` in W16**), while burning **₹2.63L** in incremental night variable CM (**−₹129.20 per incremental order**) and lowering total Day + Night variable CM by **−₹7.47/user (`p = 0.020`)**.
2. **Keep Night Owl live in Bengaluru & Mumbai** (4 night stores each): **85.7%** of night buyers repeat (**83.3%** paying ₹25 in control), retention holds flat at **31–34%/week**, and Bengaluru already generates **+₹72,585 / 8 weeks** at control-only volume.
3. **Consolidate Gurugram & Hyderabad (4 → 2 night stores each):** these two cities drive **83.8%** of total losses at **22.6–23.4 orders/store-night** (break-even = **37.1** @ ₹25 fee). Pausing 2 stores each slashes their combined 8-week loss from **−₹4.32L to −₹0.36L** even after a 20% attrition haircut.
4. **Combined conservative turnaround:** **−₹6,31,513 → +₹27,209 / 8 weeks** (**+₹6.59L swing**, **~+₹42.8L/yr annualized**).
5. **No daytime halo effect:** all four tests (naive, DiD, ANCOVA, randomized ITT) show zero statistically significant lift in daytime orders from night usage.

---

## Quick Answers — The 12 Mandatory Questions (`M3`)

| # | Question | Verified Answer |
|---|---|---|
| **Q1** | Delivered orders after cleaning (all 16 weeks) | **316,981** delivered orders |
| **Q2** | Net GMV by city since launch, ranked | #1 Bengaluru ₹32,123,771.74 · #2 Mumbai ₹29,164,027.49 · #3 Gurugram ₹17,017,372.66 · #4 Hyderabad ₹16,815,852.52 |
| **Q3** | Night share of orders since launch | **16.89%** (29,343 / 173,726) |
| **Q4** | AOV (GMV) since launch | Night: **₹475.08** · Day: **₹575.30** |
| **Q5** | On-time % since launch | Night: **80.31%** · Day: **66.58%** |
| **Q6** | Contribution margin / order since launch | Night: **−₹21.52** · Day: **+₹97.17** |
| **Q7** | Most negative CM / night order city | **Hyderabad** (−₹52.14 / night order) |
| **Q8** | Night repeat rate (2+ orders since launch) | **85.72%** (7,687 / 8,968) |
| **Q9** | Refund rate (refunded GMV % of GMV) | Night: **2.72%** · Day: **1.81%** |
| **Q10** | Duplicate order rows removed | **3,702** (1,133 exact + 2,569 canonical) |
| **Q11** | Raw rows with timestamps in UTC | **102,224** (`legacy_pos`; 17,710 flip Day/Night) |
| **Q12** | Experiment night orders/user & % lift | Free delivery: **0.7467** · Control: **0.6501** · Lift: **+14.86%** |

Full exact SQLite SQL queries: [`sql/03_business_questions.sql`](sql/03_business_questions.sql) and [`data/processed/q1_to_q12_answers.csv`](data/processed/q1_to_q12_answers.csv).

---

## Key Deliverables

| Requirement | File |
|---|---|
| **M1** Data Quality Audit | [`data/processed/data_quality_log.csv`](data/processed/data_quality_log.csv) · [`reports/figures/01_data_quality_waterfall.png`](reports/figures/01_data_quality_waterfall.png) |
| **M2** Unit Economics | [`sql/02_unit_economics.sql`](sql/02_unit_economics.sql) · [`data/processed/unit_economics_city.csv`](data/processed/unit_economics_city.csv) |
| **M3** 12 Questions & SQL | [`sql/03_business_questions.sql`](sql/03_business_questions.sql) · [`data/processed/q1_to_q12_answers.csv`](data/processed/q1_to_q12_answers.csv) |
| **M4** Experiment Readout | [`data/processed/experiment_readout.csv`](data/processed/experiment_readout.csv) · [`reports/figures/06_experiment_novelty_weekly.png`](reports/figures/06_experiment_novelty_weekly.png) |
| **M5** Live Dashboard | [`app.py`](app.py) (8 interactive tabs + CFO Simulator + filters + store drill-down) |
| **M6** 1-Page CFO Memo | [`reports/CFO_Memo.pdf`](reports/CFO_Memo.pdf) · [`reports/CFO_Memo.md`](reports/CFO_Memo.md) |
| **M7** Full Report + AI Judgment | [`reports/Full_Analysis_Report.pdf`](reports/Full_Analysis_Report.pdf) · [`reports/Full_Analysis_Report.md`](reports/Full_Analysis_Report.md) |
| Reproducible Notebook | [`notebooks/zippto_night_owl_analysis.ipynb`](notebooks/zippto_night_owl_analysis.ipynb) |
| **Bonus 1** Halo / Habit Analysis | [`data/processed/halo_analysis.csv`](data/processed/halo_analysis.csv) |
| **Bonus 2** 4-Week Demand Forecast | [`data/processed/night_forecast_4w.csv`](data/processed/night_forecast_4w.csv) (Holt-Winters, MAPE 2.85%) |
| **Bonus 3** Ask the Data Chat | [`src/nl_to_sql.py`](src/nl_to_sql.py) (Tab 8 in Streamlit, offline NL-to-SQL + read-only SQL) |
| Automated Verification | [`tests/test_pipeline.py`](tests/test_pipeline.py) (`pytest`) |

---

## Repository Layout

```text
zippto_night_owl/
├── data/
│   ├── raw/                  # Untouched original 9 files from zippto_night_owl_v1.1.zip
│   └── processed/            # Parquet datasets, CSV tables, JSON summary, local zippto.db
├── sql/                      # Pure SQLite SQL: cleaning, margin, Q1-Q12, bonus views
├── src/                      # Reproducible Python pipeline, stats, charts, PDFs, NL-to-SQL
├── notebooks/                # Executed Jupyter notebook
├── reports/                  # 1-page CFO Memo PDF/MD + Full Report PDF/MD + 7 PNG figures
├── tests/                    # Automated pytest verification suite
├── app.py                    # Interactive Streamlit dashboard (M5 + Ask the Data)
└── requirements.txt
```

## How to Run Locally

```bash
# 1. Create & activate virtual environment
python -m venv .venv
.venv\Scripts\activate      # Windows (or: source .venv/bin/activate on macOS/Linux)
pip install -r requirements.txt

# 2. Reproduce entire SQL + analysis + charts + PDFs + notebook from data/raw/
python src/build_pipeline.py
python src/run_analysis.py
python src/generate_charts.py
python src/generate_reports.py
python src/build_notebook.py

# 3. Verify all numbers, row conservation, SQL-vs-Pandas parity & chat engine
pytest -v

# 4. Launch the interactive Streamlit dashboard
streamlit run app.py
```

## Publish Submission (GitHub + Live Streamlit Cloud)

> `data/processed/zippto.db` (446 MB) is ignored via `.gitignore` so the repository stays lightweight (<25 MB). Both `app.py` and `src/nl_to_sql.py` run directly on the committed Parquet files + automatic in-memory SQLite fallback — and anyone can rebuild `zippto.db` locally via `python src/build_pipeline.py`.

```bash
git remote add origin https://github.com/<your-username>/zippto-night-owl.git
git branch -M main
git push -u origin main
```

Then deploy live in 1 minute on **Streamlit Community Cloud** (`share.streamlit.io`): select the public repo, branch `main`, main file `app.py`, and click **Deploy**.
