"""
Generate and execute the case-study notebooks on the current real data.

    python -m notebooks.build_notebooks

The notebooks are written from code (so they stay in sync with the analytics
package) and executed top to bottom; the committed .ipynb files therefore show
real outputs from the last daily run.
"""

from __future__ import annotations

from pathlib import Path

import nbformat
from nbconvert.preprocessors import ExecutePreprocessor
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook

HERE = Path(__file__).resolve().parent

SETUP = """import sys, warnings
from pathlib import Path
sys.path.insert(0, str(Path.cwd().parent))
warnings.filterwarnings("ignore")
import pandas as pd
pd.set_option("display.max_columns", 30); pd.set_option("display.width", 160)
from analytics import data, config"""

NOTEBOOKS = {
    "01_data_collection_and_quality.ipynb": [
        ("md", "# 1 · Data collection and data quality\n\nThe dataset is built by a scheduled scraper "
               "(GitHub Actions, every 6 hours) that reads fixed product pages on Amazon.in and Flipkart, "
               "validates each reading and appends it to `data/real/`. Every attempt is logged, including "
               "failures, so collection reliability is itself measurable.\n\n**Questions:** How much real data "
               "do we have? How reliable is collection, per retailer? How does it compare with the team's "
               "original 2025 scraper?"),
        ("code", SETUP),
        ("code", "runs, obs = data.load_runs(), data.load_observations()\n"
                 "print(f'{runs.run_id.nunique()} runs, {len(runs)} fetch attempts, {len(obs)} accepted readings')\n"
                 "print('first run:', runs.started_at.min(), '| last run:', runs.started_at.max())"),
        ("md", "### Outcome of every fetch, by retailer\n`blocked`/`throttled` = the retailer challenged the "
               "collector (it backs off, never bypasses); `site_error` = the retailer's own error page; "
               "`rejected` = a price was found but failed validation."),
        ("code", "runs.pivot_table(index='source', columns='status', values='run_id', aggfunc='count', fill_value=0)"),
        ("code", "from analytics import quality\ncard = quality.scorecard()\nprint('Score:', card.get('score'))\n"
                 "pd.DataFrame(card['checks'])[['check', 'status', 'detail']]"),
        ("md", "### Before vs after\nThe 2025 scraper read *search results* pages. Applying today's validation "
               "rules to its 102 readings shows why its data could not be used."),
        ("code", "legacy = data.load_legacy()\nlegacy['validation'].value_counts().to_frame('readings')"),
        ("code", "pd.DataFrame(card['comparison']).T"),
        ("md", "**Takeaway:** the new collector stores fewer readings per attempt when a retailer blocks it, "
               "but everything it stores is a validated price for the exact tracked variant. Failures are "
               "recorded as failures instead of being written into the data as fake prices."),
    ],
    "02_exploratory_analysis.ipynb": [
        ("md", "# 2 · Exploratory analysis\n\nDaily prices per listing, discounts from MRP, offer prices and the "
               "cross-retailer gap, all from real scraped data. Days without a valid reading stay as gaps; "
               "they are never filled with guesses."),
        ("code", SETUP + "\n%matplotlib inline"),
        ("code", "panel = data.daily_panel()\nprint(panel.loc[panel.observed, 'date'].nunique(), 'days,',\n"
                 "      panel.groupby(['model', 'source']).ngroups, 'listings')\n"
                 "data.days_per_series(panel).to_frame('days with a reading')"),
        ("code", "from analytics import insights\nsnap = insights.snapshot(panel)\n"
                 "snap[['category', 'model', 'source', 'price', 'mrp', 'discount_pct', 'offer_price', "
                 "'offer_saving_pct', 'rating', 'review_count', 'in_stock']].round(1)"),
        ("code", "import matplotlib.pyplot as plt\nfrom analytics import charts\n"
                 "seen = panel[panel.observed]\nfor model, g in seen.groupby('model'):\n"
                 "    fig, ax = charts.figure(7, 2.6)\n"
                 "    for source, s in g.groupby('source'):\n"
                 "        ax.plot(s.date, s.price, marker='o', ms=4, lw=2, color=charts.RETAILER.get(source), label=source)\n"
                 "    charts.style(ax, model); charts.rupees(ax); ax.legend(frameon=False); plt.show()"),
        ("md", "### SQL on the warehouse\nThe same data, modelled as a star schema (`analytics/warehouse.py`). "
               "Two of the 18 documented queries in `analytics/sql/`:"),
        ("code", "import sqlite3\nfrom analytics import warehouse\nwarehouse.build()\ncon = sqlite3.connect(config.WAREHOUSE)\n"
                 "q = (config.ROOT / 'analytics/sql/01_latest_price_per_listing.sql').read_text()\npd.read_sql(q, con)"),
        ("code", "q = (config.ROOT / 'analytics/sql/06_price_change_frequency.sql').read_text()\npd.read_sql(q, con)"),
        ("code", "result = insights.run()\nfor f in result.get('findings', []):\n    print('•', f['finding'])"),
    ],
    "03_modelling.ipynb": [
        ("md", "# 3 · Modelling: forecasting, explainability, elasticity, price-drop events\n\n"
               "Each method has a minimum amount of real history below which its output would be noise "
               "(`analytics/config.py`). Below that bar the module reports progress instead of results; this "
               "notebook re-executes daily, so results appear here as data accumulates."),
        ("code", SETUP),
        ("code", "from analytics import config as c\npd.Series({'forecast benchmark (days per listing)': c.MIN_DAYS_FORECAST,\n"
                 "           'elasticity (days)': c.MIN_DAYS_ELASTICITY, 'drop prediction (days)': c.MIN_DAYS_EVENTS,\n"
                 "           'drop prediction (events)': c.MIN_EVENTS}).to_frame('minimum')"),
        ("md", "## Forecast benchmark\nNaive, seasonal-naive, drift, ETS, SARIMAX, LightGBM and random forest, scored on "
               "the same expanding-window backtest; a paired bootstrap tells real wins from noise."),
        ("code", "from analytics import forecasting, explain\nfc, model, feat = forecasting.run(return_model=True)\n"
                 "print(fc.get('interpretation') or fc['message'])\n"
                 "pd.DataFrame(fc['leaderboard']) if fc['status'] == 'ready' else pd.Series(fc['progress'])"),
        ("code", "shap_result = explain.run(fc, model, feat) if model is not None else fc\n"
                 "pd.Series(shap_result['importance']).head(10) if shap_result['status'] == 'ready' else print(shap_result['message'])"),
        ("md", "## Price elasticity\nDemand proxy: daily increase in public rating count. Log-log OLS with listing and "
               "weekday fixed effects, robust errors; then a revenue simulation of candidate prices."),
        ("code", "from analytics import elasticity\nel = elasticity.run()\nprint(el.get('interpretation') or el['message'])\n"
                 "pd.DataFrame(el['simulation']) if el['status'] == 'ready' else None"),
        ("md", "## Price-drop events"),
        ("code", "from analytics import events\nev = events.run()\nprint(ev.get('message') or f\"{ev['detection']['events']} events detected\")\n"
                 "pd.DataFrame(ev['detection']['list']) if ev['status'] == 'ready' else None"),
    ],
    "04_reviews_nlp.ipynb": [
        ("md", "# 4 · Review sentiment and aspects\n\nReview snippets are collected from the same product pages as "
               "the prices (no extra requests), de-duplicated, and scored with VADER. An aspect lexicon tags "
               "what each review talks about."),
        ("code", SETUP),
        ("code", "reviews = data.load_reviews()\nprint(len(reviews), 'reviews')\nreviews.groupby(['model', 'source']).size().to_frame('reviews')"),
        ("code", "from analytics import nlp\nresult = nlp.run()\nprint(result.get('message') or "
                 "f\"sentiment {result['overall_sentiment']:+.2f}, {result['share_positive']:.0%} positive\")"),
        ("code", "pd.DataFrame(result['by_aspect']) if result['status'] == 'ready' else None"),
        ("code", "pd.DataFrame(result['by_product']) if result['status'] == 'ready' else None"),
    ],
}


def main() -> None:
    runner = ExecutePreprocessor(timeout=900, kernel_name="python3")
    for name, cells in NOTEBOOKS.items():
        nb = new_notebook(cells=[new_markdown_cell(src) if kind == "md" else new_code_cell(src) for kind, src in cells])
        nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
        runner.preprocess(nb, {"metadata": {"path": str(HERE)}})
        nbformat.write(nb, HERE / name)
        print("executed", name)


if __name__ == "__main__":
    main()
