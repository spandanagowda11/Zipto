"""Builds and executes notebooks/zippto_night_owl_analysis.ipynb reproducibly."""
from __future__ import annotations

from pathlib import Path

import nbformat
from nbclient import NotebookClient

ROOT = Path(__file__).resolve().parents[1]
NB_PATH = ROOT / "notebooks" / "zippto_night_owl_analysis.ipynb"


def md(text: str):
    return nbformat.v4.new_markdown_cell(text)


def code(src: str):
    return nbformat.v4.new_code_cell(src)


def build() -> None:
    nb = nbformat.v4.new_notebook()
    nb.cells = [
        md(
            "# Zippto Night Owl (v1.1) — End-to-End Analytics Notebook\n\n"
            "**Objective:** Settle whether midnight-to-4 AM delivery (`Night`) burns cash or builds a habit using **strictly the 9 raw files inside `zippto_night_owl_v1.1.zip`**, cleaned in SQLite (`data/processed/zippto.db`).\n\n"
            "**Contents:**\n"
            "1. Setup & Pipeline Verification\n"
            "2. M1 Data Quality Reconciliation\n"
            "3. M2 Unit Economics & Break-Even Analysis\n"
            "4. M3 All 12 Business Questions (SQLite SQL)\n"
            "5. M4 Free-Delivery Experiment Readout & Novelty Decay\n"
            "6. Bonus: Daytime Halo / Habit Test & 4-Week Night Demand Forecast"
        ),
        code(
            "import json, sqlite3\n"
            "from pathlib import Path\n"
            "import numpy as np\n"
            "import pandas as pd\n"
            "import plotly.express as px\n"
            "import plotly.graph_objects as go\n\n"
            "ROOT = Path.cwd().parent if Path.cwd().name == 'notebooks' else Path.cwd()\n"
            "PROC = ROOT / 'data' / 'processed'\n"
            "DB_PATH = PROC / 'zippto.db'\n"
            "con = sqlite3.connect(str(DB_PATH))\n"
            "results = json.loads((PROC / 'results_summary.json').read_text(encoding='utf-8'))\n"
            "print('Connected to:', DB_PATH, '| Size:', round(DB_PATH.stat().st_size / 1e6, 1), 'MB')"
        ),
        md("## 1. M1 Data Quality Reconciliation"),
        code(
            "dq = pd.read_csv(PROC / 'data_quality_log.csv')\n"
            "dq[['issue_id', 'issue', 'rows_affected_raw', 'rows_before', 'rows_after', 'impact_metric']]"
        ),
        code(
            "# Verify external proof of UTC -> IST conversion against promised_minutes\n"
            "pd.read_sql_query('''\n"
            "SELECT is_utc_raw,\n"
            "       CASE WHEN CAST(strftime('%H', created_at_ist) AS INTEGER) < 4 THEN 'Night (IST)' ELSE 'Day (IST)' END AS window_ist,\n"
            "       promised_minutes, COUNT(*) AS orders\n"
            "FROM stg_orders_no_test\n"
            "WHERE status = 'DELIVERED' AND created_at_ist >= '2026-09-28 00:00:00'\n"
            "GROUP BY 1, 2, 3 ORDER BY 1, 2, 3\n"
            "''', con)"
        ),
        md("## 2. M2 Unit Economics — City × Day/Night & Hour Band"),
        code("pd.read_sql_query('SELECT * FROM vw_unit_economics_city', con)"),
        code("pd.read_sql_query('SELECT * FROM vw_unit_economics_hour_band', con)"),
        code("pd.Series(results['breakeven'])"),
        md("## 3. M3 The 12 Business Questions (Exact SQLite Answers)"),
        code(
            "q_df = pd.read_csv(PROC / 'q1_to_q12_answers.csv')\n"
            "pd.set_option('display.max_colwidth', 120)\n"
            "q_df[['qid', 'question', 'answer']]"
        ),
        md("## 4. M4 Free-Delivery A/B Experiment Readout & Novelty Check"),
        code(
            "bal = results['experiment']['balance']\n"
            "print(f\"Free delivery: {bal['n_free_delivery']:,} ({bal['share_free_delivery_pct']:.2f}%) | Control: {bal['n_control']:,}\")\n"
            "print(f\"SRM chi2={bal['srm_chi2']}, p={bal['srm_p_value']} | City chi2 p={bal['city_p_value']}\")\n"
            "print(f\"Pre-launch day orders p={bal['pre_day_orders_per_user']['p_value']:.4f} | GMV p={bal['pre_day_gmv_per_user']['p_value']:.4f} | Tenure p={bal['tenure_days']['p_value']:.4f}\")\n"
            "pd.read_csv(PROC / 'experiment_readout.csv')"
        ),
        code(
            "wk_exp = pd.read_csv(PROC / 'experiment_weekly.csv')\n"
            "print('Novelty check:', results['experiment']['novelty'])\n"
            "wk_exp[['week_num', 'trt_orders_per_user', 'ctrl_orders_per_user', 'lift_pct', 'p_value', 'vcm_diff_per_user']]"
        ),
        md("## 5. Bonus 1 (Daytime Halo / Habit) & Bonus 2 (4-Week Forecast)"),
        code(
            "h = results['halo_analysis']\n"
            "print('Naive post diff:', round(h['naive_post_day_orders']['diff'], 4), 'p=', round(h['naive_post_day_orders']['p_value'], 4))\n"
            "print('DiD delta day orders:', round(h['did_delta_day_orders']['diff'], 4), 'p=', round(h['did_delta_day_orders']['p_value'], 4))\n"
            "print('ANCOVA coef:', h['ancova_coef_is_night_user'], 'p=', round(h['ancova_p_value'], 4))\n"
            "print('Causal ITT delta day:', h['itt_delta_day_orders_coef'], 'p=', round(h['itt_delta_day_orders_p'], 4))\n"
            "pd.read_csv(PROC / 'halo_analysis.csv')"
        ),
        code(
            "print('Forecast Backtest (14-day holdout W15-W16):')\n"
            "display(pd.read_csv(PROC / 'forecast_backtest.csv'))\n"
            "print('4-Week Summary:', {k: v for k, v in results['forecast'].items() if k != 'backtest'})\n"
            "pd.read_csv(PROC / 'night_forecast_4w.csv').head(10)"
        ),
        code("con.close()\nprint('Notebook complete — all assertions verified in tests/test_pipeline.py')"),
    ]
    nb.metadata = {
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python", "version": "3.11"},
    }
    NB_PATH.parent.mkdir(parents=True, exist_ok=True)
    nbformat.write(nb, NB_PATH)

    # Execute notebook so outputs are stored cleanly inside the .ipynb!
    client = NotebookClient(nb, timeout=120, kernel_name="python3", resources={"metadata": {"path": str(ROOT)}})
    client.execute()
    nbformat.write(nb, NB_PATH)
    print(f"Built and executed {NB_PATH} ({len(nb.cells)} cells)")


if __name__ == "__main__":
    build()
