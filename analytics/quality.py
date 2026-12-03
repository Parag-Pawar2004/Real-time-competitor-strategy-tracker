"""
Data-quality monitoring for the scraped dataset.

Computed from runs.csv (every attempt, including failures) and
observations.csv (accepted readings). Produces a scorecard of checks with
pass / warn / fail, per-target reliability, and a before/after comparison with
the team's original 2025 scraper.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import data

STALE_HOURS = 24          # a target with no accepted reading for this long is stale
FAILURE_STREAK_WARN = 4   # consecutive failed attempts (= one day at 6-hourly runs)
OUTLIER_Z = 4.0


def _check(name: str, status: str, detail: str, value=None) -> dict:
    return {"check": name, "status": status, "detail": detail, "value": value}


def target_reliability(runs: pd.DataFrame, now: pd.Timestamp) -> pd.DataFrame:
    rows = []
    for (model, source), group in runs.sort_values("started_at").groupby(["model", "source"]):
        statuses = group["status"].tolist()
        streak = 0
        for status in reversed(statuses):
            if status == "ok":
                break
            streak += 1
        ok = group[group["status"] == "ok"]
        failures = group[group["status"] != "ok"]
        last_ok = ok["started_at"].max() if not ok.empty else pd.NaT
        rows.append({
            "category": group["category"].iloc[-1] if "category" in group else "",
            "model": model, "source": source,
            "attempts": len(group), "stored": len(ok),
            "success_rate": round(len(ok) / len(group), 3),
            "failure_streak": streak,
            "last_ok": last_ok.isoformat() if pd.notna(last_ok) else None,
            "hours_since_ok": round((now - last_ok).total_seconds() / 3600, 1) if pd.notna(last_ok) else None,
            "top_failure": (failures["status"] + ": " + failures["message"].fillna("").str[:80])
            .value_counts().index[0] if not failures.empty else "",
            "status_counts": group["status"].value_counts().to_dict(),
        })
    return pd.DataFrame(rows)


def price_outliers(panel: pd.DataFrame) -> pd.DataFrame:
    """Daily moves far outside a series' own typical move (robust z-score)."""
    out = []
    for (model, source), group in panel[panel["observed"]].groupby(["model", "source"]):
        change = group.set_index("date")["price"].pct_change().dropna()
        if len(change) < 7:
            continue
        mad = (change - change.median()).abs().median()
        if mad == 0:
            mad = change.abs().mean() or np.nan
        z = (change - change.median()) / (1.4826 * mad)
        for date, value in z[z.abs() > OUTLIER_Z].items():
            out.append({"model": model, "source": source, "date": str(date.date()),
                        "change_pct": round(100 * change[date], 2), "robust_z": round(float(value), 1)})
    return pd.DataFrame(out)


def legacy_comparison(runs: pd.DataFrame) -> dict:
    legacy = data.load_legacy()
    result = {}
    if not legacy.empty:
        result["legacy_2025"] = {
            "method": "search results pages",
            "readings": int(len(legacy)),
            "accepted_share": round(float((legacy["validation"] == "ok").mean()), 3),
            "rejection_reasons": legacy.loc[legacy["validation"] != "ok", "validation"].value_counts().to_dict(),
        }
    if not runs.empty:
        result["current"] = {
            "method": "fixed product pages, structured data first",
            "attempts": int(len(runs)),
            "accepted_share": round(float((runs["status"] == "ok").mean()), 3),
            "status_counts": runs["status"].value_counts().to_dict(),
        }
    return result


def scorecard() -> dict:
    runs = data.load_runs()
    obs = data.load_observations()
    if runs.empty:
        return {"status": "collecting", "message": "No collection runs recorded yet.",
                "checks": [], "targets": [], "comparison": legacy_comparison(runs)}

    now = runs["started_at"].max()
    reliability = target_reliability(runs, now)
    panel = data.daily_panel(obs)
    checks = []

    overall = float((runs["status"] == "ok").mean())
    checks.append(_check(
        "Collection success rate", "pass" if overall >= 0.8 else "warn" if overall >= 0.4 else "fail",
        f"{overall:.0%} of {len(runs)} page fetches produced an accepted price.", round(overall, 3)))

    blocked = float(runs["status"].isin(["blocked", "throttled", "disallowed"]).mean())
    checks.append(_check(
        "Blocking / throttling", "pass" if blocked < 0.1 else "warn" if blocked < 0.5 else "fail",
        f"{blocked:.0%} of fetches were challenged, throttled or disallowed by robots.txt.", round(blocked, 3)))

    rejected = runs[runs["status"] == "rejected"]
    checks.append(_check(
        "Validation rejections", "pass" if len(rejected) == 0 else "warn",
        f"{len(rejected)} readings rejected by price band, title or jump checks (kept out of the data).",
        int(len(rejected))))

    stale = reliability[(reliability["hours_since_ok"].isna()) | (reliability["hours_since_ok"] > STALE_HOURS)]
    checks.append(_check(
        "Freshness", "pass" if stale.empty else "warn" if len(stale) < len(reliability) else "fail",
        "All targets have a reading from the last 24 h." if stale.empty else
        f"{len(stale)} of {len(reliability)} targets have no accepted reading in {STALE_HOURS} h: "
        + ", ".join(f"{r.model} ({r.source})" for r in stale.itertuples()), int(len(stale))))

    streaks = reliability[reliability["failure_streak"] >= FAILURE_STREAK_WARN]
    checks.append(_check(
        "Scraper drift", "pass" if streaks.empty else "warn",
        "No target is failing repeatedly." if streaks.empty else
        f"{len(streaks)} targets have failed {FAILURE_STREAK_WARN}+ runs in a row; selectors or URLs may need updating.",
        int(len(streaks))))

    if not obs.empty:
        dupes = int(obs.duplicated(["model", "source", "observed_at"]).sum())
        checks.append(_check("Duplicate readings", "pass" if dupes == 0 else "warn",
                             f"{dupes} duplicate (product, retailer, timestamp) rows.", dupes))
        observed = panel.groupby(["model", "source"])["observed"].mean()
        coverage = float(observed.mean()) if len(observed) else 0.0
        checks.append(_check(
            "Daily coverage", "pass" if coverage >= 0.9 else "warn",
            f"{coverage:.0%} of series-days since each series started have at least one reading.",
            round(coverage, 3)))
        methods = obs["method"].fillna("unknown").str.split(":").str[0].value_counts(normalize=True)
        structured = float(methods.get("json-ld", 0) + methods.get("meta", 0))
        checks.append(_check(
            "Parsing method", "pass" if structured >= 0.5 else "warn",
            f"{structured:.0%} of prices came from structured data (stable); the rest from CSS selectors (fragile).",
            round(structured, 3)))
        outliers = price_outliers(panel)
        checks.append(_check(
            "Price outliers", "pass" if outliers.empty else "warn",
            f"{len(outliers)} daily moves beyond {OUTLIER_Z:g} robust standard deviations "
            "(real sales or parsing slips; listed for review).", int(len(outliers))))
    else:
        outliers = pd.DataFrame()

    weights = {"pass": 1.0, "warn": 0.5, "fail": 0.0}
    score = round(100 * np.mean([weights[c["status"]] for c in checks]))
    return {
        "status": "ready",
        "score": int(score),
        "as_of": now.isoformat(),
        "runs": int(runs["run_id"].nunique()),
        "first_run": runs["started_at"].min().isoformat(),
        "accepted_readings": int(len(obs)),
        "checks": checks,
        "targets": reliability.to_dict("records"),
        "outliers": outliers.to_dict("records"),
        "comparison": legacy_comparison(runs),
    }
