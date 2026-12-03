"""Markdown reports for data quality and the data-science modules."""

from __future__ import annotations

import pandas as pd

from . import config


def _progress(result: dict) -> str:
    p = result.get("progress")
    bar = ""
    if p:
        filled = int(round(p["pct"] / 10))
        bar = f" `{'█' * filled}{'░' * (10 - filled)}` {p['pct']:.0f}%"
    return f"> **Collecting data.** {result.get('message', '')}{bar}"


def quality_md(card: dict) -> str:
    lines = ["# Data-quality scorecard", ""]
    if card.get("status") != "ready":
        return "\n".join(lines + [card.get("message", "")])
    icon = {"pass": "✅ pass", "warn": "⚠️ warn", "fail": "❌ fail"}
    lines += [f"**Score: {card['score']}/100** · {card['runs']} collection runs since {card['first_run'][:10]} · "
              f"{card['accepted_readings']} accepted readings · as of {card['as_of'][:16]} IST", "",
              "| Check | Result | Detail |", "|---|---|---|"]
    lines += [f"| {c['check']} | {icon[c['status']]} | {c['detail']} |" for c in card["checks"]]
    targets = pd.DataFrame(card["targets"])
    if not targets.empty:
        lines += ["", "## Reliability per listing", "",
                  targets[["model", "source", "attempts", "stored", "success_rate", "failure_streak",
                           "hours_since_ok", "top_failure"]].to_markdown(index=False)]
    comp = card.get("comparison", {})
    if comp.get("legacy_2025") and comp.get("current"):
        old, new = comp["legacy_2025"], comp["current"]
        lines += ["", "## Before and after: the original 2025 scraper vs now", "",
                  "| | 2025 team scraper | Current collector |", "|---|---|---|",
                  f"| Method | {old['method']} | {new['method']} |",
                  f"| Readings / attempts | {old['readings']} | {new['attempts']} |",
                  f"| Accepted as valid | {old['accepted_share']:.0%} | {new['accepted_share']:.0%} |", "",
                  "Why 2025 readings were rejected (same validation rules applied retroactively):", ""]
        lines += [f"- {reason}: {count}" for reason, count in old["rejection_reasons"].items()]
        lines += ["", "The current collector's failures are mostly *blocks* (the retailer refusing automated "
                  "access), which are recorded and retried, never stored as prices. The 2025 failures were "
                  "*wrong values stored as data* (placeholders and other products' prices)."]
    return "\n".join(lines) + "\n"


def science_md(results: dict) -> str:
    lines = ["# Data-science results on real prices", "",
             "Every module below runs on the scraped data in `data/real/` only. Modules that need more history "
             "show their progress instead of results; they switch on automatically as data accumulates "
             "(the analytics workflow reruns daily).", ""]

    f = results["forecasting"]
    lines += [f"## 1. Forecast benchmark ({config.FORECAST_HORIZON}-day horizon)", ""]
    if f.get("status") == "ready":
        board = pd.DataFrame(f["leaderboard"])
        lines += [f["interpretation"], "", f"Rolling-origin backtest over {f['origins']} origins on "
                  f"{len(f['series'])} listings.", "",
                  board[["method", "forecasts", "mae_rupees", "mape_pct", "mase", "gain_vs_naive_rupees",
                         "gain_ci90", "beats_naive"]].to_markdown(index=False)]
    else:
        lines.append(_progress(f))

    e = results["explainability"]
    lines += ["", "## 2. Explainability (SHAP)", ""]
    if e.get("status") == "ready":
        lines += [f"![SHAP importance](figures/{e['figure']})", "", "Latest forecasts and their main drivers:", ""]
        for item in e["latest_explanations"]:
            drivers = "; ".join(f"{d['feature']} {d['effect_pct']:+.2f}%" for d in item["drivers"])
            lines.append(f"- **{item['listing']}**: {item['predicted_change_pct']:+.2f}% expected. Drivers: {drivers}")
    else:
        lines.append(_progress(e))

    el = results["elasticity"]
    lines += ["", "## 3. Price elasticity and pricing simulation", ""]
    if el.get("status") == "ready":
        lines += [el["interpretation"], "", f"Demand proxy: {el['demand_proxy']}. "
                  f"{el['observations']} listing-days, p = {el['p_value']}.", "",
                  pd.DataFrame(el["simulation"]).to_markdown(index=False)]
    else:
        lines.append(_progress(el))

    ev = results["events"]
    lines += ["", "## 4. Price-drop events", ""]
    if ev.get("status") == "ready":
        det = ev["detection"]
        lines.append(f"{det['events']} drop events (≥{det['threshold_pct']:.0f}% below the prior 7-day high) "
                     "detected so far.")
        if det["list"]:
            lines += ["", pd.DataFrame(det["list"]).to_markdown(index=False)]
        pred = ev.get("prediction", {})
        lines += ["", "**Drop prediction (next 7 days):**", ""]
        if pred.get("status") == "ready":
            lines += [pred["interpretation"], "", pd.DataFrame(pred["models"]).to_markdown(index=False)]
        else:
            lines.append(_progress(pred) if pred.get("progress") else f"> {pred.get('message', '')}")
    else:
        lines.append(_progress(ev))

    n = results["nlp"]
    lines += ["", "## 5. Review sentiment and topics", ""]
    if n.get("status") == "ready":
        corr = n["rating_sentiment_correlation"]
        lines += [f"{n['reviews']} review snippets. Average sentiment {n['overall_sentiment']:+.2f}; "
                  f"{n['share_positive']:.0%} positive, {n['share_negative']:.0%} negative."
                  + (f" Sentiment vs star rating correlation: {corr:.2f}." if corr is not None else ""), ""]
        if n.get("figure"):
            lines += [f"![Aspects](figures/{n['figure']})", ""]
        lines += [pd.DataFrame(n["by_product"]).to_markdown(index=False), ""]
        t = n["topics"]
        if t.get("status") == "ready":
            lines += ["**Topics (NMF):**", ""] + [f"- Topic {x['topic']} ({x['reviews']} reviews): "
                                                   + ", ".join(x["top_terms"]) for x in t["topics"]]
        else:
            lines.append(_progress(t))
    else:
        lines.append(_progress(n))
    return "\n".join(lines) + "\n"
