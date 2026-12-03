"""Analytics modules: gating on real-data sufficiency, and the full code paths.

The 'ready' paths are exercised on a generated TEST FIXTURE written to a temp
directory. It exists only to prove the code runs and computes correctly; no
report, chart or number shown in the project is ever produced from it.
"""

from __future__ import annotations

import csv
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
import pytest

from analytics import config


def write_fixture(root, days=75, reviews=80, seed=1):
    rng = np.random.default_rng(seed)
    data_dir = root / "data" / "real"
    data_dir.mkdir(parents=True)
    obs, runs = [], []
    start = datetime(2026, 1, 1, 6, tzinfo=timezone.utc)
    listings = [("Smartphone", "Phone A", "Amazon", 60000), ("Smartphone", "Phone A", "Flipkart", 59000),
                ("Laptop", "Laptop B", "Amazon", 95000), ("Laptop", "Laptop B", "Flipkart", 97000)]
    for category, model, source, base in listings:
        price, ratings = base, 1000
        for d in range(days):
            if rng.random() < 0.15:
                price = round(base * (1 - rng.choice([0, 0.03, 0.08, 0.12])), -2)
            ratings += int(rng.poisson(20 * (base / price) ** 3))
            when = (start + timedelta(days=d)).isoformat()
            run_id = f"r{d}"
            ok = rng.random() > 0.05
            runs.append({"run_id": run_id, "started_at": when, "trigger": "test", "category": category,
                         "model": model, "source": source, "status": "ok" if ok else "blocked",
                         "http_status": 200, "price": price if ok else "", "method": "json-ld",
                         "message": "", "url": "u"})
            if ok:
                obs.append({"observed_at": when, "run_id": run_id, "category": category, "model": model,
                            "variant": "", "source": source, "price": price, "mrp": base * 1.1, "rating": 4.5,
                            "review_count": ratings, "in_stock": True, "method": "json-ld", "title": model,
                            "url": "u", "offer_price": price * 0.95})
    words = ["battery is great", "camera is poor", "display is bright and smooth", "heating problem",
             "value for money", "delivery was late", "sound quality is amazing", "terrible software update"]
    rev = [{"review_id": i, "first_seen_at": start.isoformat(), "category": "Smartphone", "model": "Phone A",
            "source": "Flipkart", "rating": float(rng.integers(1, 6)), "title": "",
            "text": f"{words[i % 8]} and {words[(i * 3) % 8]} {i}", "review_date": ""} for i in range(reviews)]
    for name, rows in (("observations", obs), ("runs", runs), ("reviews", rev)):
        with (data_dir / f"{name}.csv").open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    return data_dir


@pytest.fixture
def fixture_paths(tmp_path, monkeypatch):
    data_dir = write_fixture(tmp_path)
    for name, value in {
        "DATA_DIR": data_dir, "OBSERVATIONS": data_dir / "observations.csv", "RUNS": data_dir / "runs.csv",
        "REVIEWS": data_dir / "reviews.csv", "LEGACY": data_dir / "none.csv",
        "REPORTS": tmp_path / "reports", "FIGURES": tmp_path / "reports" / "figures",
        "BI_EXPORTS": tmp_path / "bi", "WAREHOUSE": tmp_path / "bi" / "w.db", "SITE": tmp_path / "site",
        "REGISTRY": tmp_path / "models" / "registry.json", "MLFLOW_DIR": tmp_path / "mlruns",
    }.items():
        monkeypatch.setattr(config, name, value)
    return tmp_path


@pytest.fixture
def empty_paths(tmp_path, monkeypatch):
    for name in ("OBSERVATIONS", "RUNS", "REVIEWS", "LEGACY"):
        monkeypatch.setattr(config, name, tmp_path / f"{name}.csv")
    for name, value in {"REPORTS": tmp_path / "r", "FIGURES": tmp_path / "r" / "f", "BI_EXPORTS": tmp_path / "b",
                        "WAREHOUSE": tmp_path / "b" / "w.db", "SITE": tmp_path / "s",
                        "REGISTRY": tmp_path / "m.json", "MLFLOW_DIR": tmp_path / "ml"}.items():
        monkeypatch.setattr(config, name, value)
    return tmp_path


def test_daily_panel_keeps_gaps_visible(fixture_paths):
    from analytics import data
    panel = data.daily_panel()
    assert panel.groupby(["model", "source"])["date"].nunique().min() >= 73
    assert (~panel["observed"]).sum() > 0          # blocked days stay as gaps
    assert panel.loc[~panel["observed"], "price"].isna().all()


def test_modules_report_collecting_without_data(empty_paths):
    from analytics import elasticity, events, forecasting, insights, nlp
    for module in (forecasting, elasticity, events, nlp, insights):
        result = module.run()
        assert result["status"] == "collecting"
        assert "progress" in result


def test_quality_scorecard(fixture_paths):
    from analytics import quality
    card = quality.scorecard()
    assert card["status"] == "ready" and 0 <= card["score"] <= 100
    names = {c["check"] for c in card["checks"]}
    assert {"Collection success rate", "Freshness", "Daily coverage"} <= names


def test_warehouse_and_every_sql_query_runs(fixture_paths):
    from analytics import sql_runner, warehouse
    counts = warehouse.build()
    assert 290 <= counts["fact_daily_price"] <= 300
    results = {r["name"]: r["rows"] for r in sql_runner.run_all()}
    assert len(results) == 18
    assert results["04_share_of_days_cheaper"] == 2
    assert results["11_price_drop_events"] > 0
    assert (fixture_paths / "reports" / "sql_results.md").exists()


def test_insights_compare_retailers(fixture_paths):
    from analytics import insights
    result = insights.run()
    assert result["status"] == "ready" and result["trends"] == "ready"
    assert any("cheaper" in f["finding"] for f in result["findings"])
    assert "price_history" in result["figures"]


def test_forecast_benchmark_and_shap(fixture_paths):
    from analytics import explain, forecasting
    result, model, feat = forecasting.run(return_model=True)
    assert result["status"] == "ready"
    methods = {r["method"] for r in result["leaderboard"]}
    assert {"naive", "seasonal_naive", "ets", "sarimax", "lightgbm", "random_forest"} <= methods
    naive = next(r for r in result["leaderboard"] if r["method"] == "naive")
    assert naive["mase"] == 1.0
    shap_result = explain.run(result, model, feat)
    assert shap_result["status"] == "ready" and len(shap_result["latest_explanations"]) == 4


def test_elasticity_recovers_negative_effect(fixture_paths):
    from analytics import elasticity
    result = elasticity.run()
    assert result["status"] == "ready"
    assert result["elasticity"] < 0               # fixture demand falls as price rises
    assert {s["policy"] for s in result["simulation"]} >= {"hold", "cut 5%", "match other retailer"}


def test_events_detect_and_predict(fixture_paths):
    from analytics import events
    result = events.run()
    assert result["detection"]["events"] >= 8
    assert result["prediction"]["status"] in ("ready", "collecting")


def test_nlp_sentiment_and_aspects(fixture_paths):
    from analytics import nlp
    result = nlp.run()
    assert result["status"] == "ready" and result["reviews"] == 80
    aspects = {a["aspects"]: a["avg_sentiment"] for a in result["by_aspect"]}
    assert aspects["battery"] > aspects["heating"]
    assert result["topics"]["status"] == "ready"


def test_run_all_writes_summary_registry_and_site(fixture_paths):
    from analytics import run_all
    summary = run_all.main(write_notebooks=False)
    assert set(summary["modules"]) >= {"quality", "insights", "forecasting", "explainability", "elasticity",
                                       "events", "nlp", "sql"}
    assert (fixture_paths / "models" / "registry.json").exists()
    html = (fixture_paths / "site" / "index.html").read_text()
    assert "Competitor" in html and "summary-data" in html
    assert pd.read_json(fixture_paths / "reports" / "summary.json", typ="series") is not None
