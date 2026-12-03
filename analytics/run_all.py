"""
Run the whole analytics layer on the real data and publish the outputs.

    python -m analytics.run_all

Writes
  reports/summary.json         machine-readable results of every module
  reports/*.md + figures/      human-readable reports
  bi/exports/*.csv             star-schema tables for Power BI / Tableau
  models/registry.json         data fingerprint + commit behind every result
  site/index.html              the public dashboard (GitHub Pages)
"""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from . import (
    config,
    data,
    elasticity,
    events,
    explain,
    forecasting,
    insights,
    nlp,
    quality,
    reports,
    site,
    sql_runner,
    tracking,
    warehouse,
)


def _jsonable(value):
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating, float)):
        return None if np.isnan(value) else round(float(value), 6)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, (pd.Timestamp, datetime)):
        return value.isoformat()
    if value is pd.NaT:
        return None
    return value


def _timed(fn, *args, **kwargs):
    start = time.perf_counter()
    try:
        result = fn(*args, **kwargs)
    except Exception as error:  # a broken module must not hide the others
        result = {"status": "error", "message": f"{type(error).__name__}: {error}"}
    return result, round(time.perf_counter() - start, 2)


def main(write_notebooks: bool = True) -> dict:
    config.FIGURES.mkdir(parents=True, exist_ok=True)
    timings = {}
    counts, timings["warehouse"] = _timed(warehouse.build)
    sql, timings["sql"] = _timed(sql_runner.run_all)
    card, timings["quality"] = _timed(quality.scorecard)
    ins, timings["insights"] = _timed(insights.run)
    out, timings["forecasting"] = _timed(forecasting.run, return_model=True)
    fc, model, feat = out if isinstance(out, tuple) else (out, None, None)
    shp, timings["explainability"] = _timed(explain.run, fc, model, feat) if model is not None else (
        {**fc, "message": "SHAP waits for the forecast benchmark. " + fc.get("message", "")}, 0)
    el, timings["elasticity"] = _timed(elasticity.run)
    ev, timings["events"] = _timed(events.run)
    tx, timings["nlp"] = _timed(nlp.run)

    panel = data.daily_panel()
    results = {"quality": card, "insights": ins, "forecasting": fc, "explainability": shp,
               "elasticity": el, "events": ev, "nlp": tx,
               "sql": {"status": "ready", "queries": sql, "tables": counts}}
    fingerprint = data.fingerprint()
    registry = tracking.log(results, fingerprint)
    summary = _jsonable({
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "data": {
            "fingerprint": fingerprint,
            "days": int(panel.loc[panel["observed"], "date"].nunique()) if not panel.empty else 0,
            "listings": int(panel.groupby(["model", "source"]).ngroups) if not panel.empty else 0,
            "first_day": str(panel["date"].min().date()) if not panel.empty else None,
            "last_day": str(panel["date"].max().date()) if not panel.empty else None,
            "readings": int(len(data.load_observations())),
            "reviews": int(len(data.load_reviews())),
        },
        "git_commit": registry["git_commit"],
        "timings_seconds": timings,
        "modules": results,
        "series": site.series_payload(panel),
    })
    config.REPORTS.mkdir(parents=True, exist_ok=True)
    (config.REPORTS / "summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False))
    (config.REPORTS / "data_quality.md").write_text(reports.quality_md(summary["modules"]["quality"]))
    (config.REPORTS / "data_science.md").write_text(reports.science_md(summary["modules"]))
    site.build(summary)
    if write_notebooks:
        from notebooks import build_notebooks

        build_notebooks.main()
    return summary


if __name__ == "__main__":
    out = main(write_notebooks=False)
    for name, result in out["modules"].items():
        print(f"{name:<15} {result.get('status'):<11} {result.get('message', '')[:90]}")
