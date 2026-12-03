"""
Pricing insights from the real scraped data: numbers, charts and plain-English
findings, each with the evidence behind it and a recommendation.

Snapshot findings need one day of data; anything about change over time waits
for MIN_DAYS_TRENDS days and says so until then.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import charts, config, data


def snapshot(panel: pd.DataFrame) -> pd.DataFrame:
    """Latest observed day per listing."""
    seen = panel[panel["observed"]].sort_values("date")
    latest = seen.groupby(["model", "source"]).tail(1).copy()
    latest["discount_pct"] = np.where(
        latest["mrp"] > latest["price"], 100 * (latest["mrp"] - latest["price"]) / latest["mrp"], 0.0)
    latest.loc[latest["mrp"].isna(), "discount_pct"] = np.nan
    latest["offer_saving_pct"] = 100 * (latest["price"] - latest["offer_price"]) / latest["price"]
    return latest.sort_values(["category", "model", "source"])


def gaps(panel: pd.DataFrame) -> pd.DataFrame:
    wide = panel[panel["observed"]].pivot_table(index=["model", "date"], columns="source", values="price")
    if not {"Amazon", "Flipkart"} <= set(wide.columns):
        return pd.DataFrame()
    wide = wide.dropna(subset=["Amazon", "Flipkart"]).reset_index()
    wide["gap_pct"] = 100 * (wide["Amazon"] - wide["Flipkart"]) / wide["Flipkart"]
    return wide


def change_stats(panel: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (model, source), group in panel[panel["observed"]].groupby(["model", "source"]):
        prices = group.sort_values("date")["price"]
        changes = prices.diff().fillna(0) != 0
        rows.append({
            "model": model, "source": source, "days": len(prices),
            "changes": int(changes.sum()), "min": prices.min(), "max": prices.max(),
            "current": prices.iloc[-1],
            "cv_pct": round(100 * prices.std(ddof=0) / prices.mean(), 2) if len(prices) > 1 else 0.0,
            "pct_above_low": round(100 * (prices.iloc[-1] - prices.min()) / prices.min(), 2),
        })
    return pd.DataFrame(rows)


# ---- figures ------------------------------------------------------------------

def fig_price_history(panel: pd.DataFrame) -> str | None:
    seen = panel[panel["observed"]]
    if seen["date"].nunique() < 2:
        return None
    models = sorted(seen["model"].unique())
    cols = 2
    rows = int(np.ceil(len(models) / cols))
    fig, axes = charts.plt.subplots(rows, cols, figsize=(10, 2.6 * rows), squeeze=False)
    for ax, model in zip(axes.flat, models, strict=False):
        for source, group in seen[seen["model"] == model].groupby("source"):
            group = group.sort_values("date")
            ax.plot(group["date"], group["price"], color=charts.RETAILER.get(source, charts.SLOTS[2]),
                    linewidth=2, marker="o", markersize=4, label=source)
        charts.style(ax, model)
        charts.rupees(ax)
        ax.legend(frameon=False, fontsize=8, loc="best")
        ax.tick_params(axis="x", rotation=30)
    for ax in list(axes.flat)[len(models):]:
        ax.set_visible(False)
    return charts.save(fig, config.FIGURES / "price_history.png")


def fig_discounts(snap: pd.DataFrame) -> str | None:
    snap = snap.dropna(subset=["discount_pct"])
    snap = snap[(snap["discount_pct"] > 0) | snap["offer_saving_pct"].notna()]
    if snap.empty:
        return None
    labels = snap["model"] + " · " + snap["source"]
    fig, ax = charts.figure(8, 0.5 * len(snap) + 1.4)
    y = np.arange(len(snap))
    ax.barh(y - 0.18, snap["discount_pct"], height=0.34, color=charts.SLOTS[0], label="Discount from MRP")
    ax.barh(y + 0.18, snap["offer_saving_pct"].fillna(0), height=0.34, color=charts.SLOTS[2],
            label="Extra saving with offers")
    for i, (d, o) in enumerate(zip(snap["discount_pct"], snap["offer_saving_pct"].fillna(0), strict=True)):
        ax.text(d + 0.3, i - 0.18, f"{d:.0f}%", va="center", fontsize=8, color=charts.TEXT)
        ax.text(o + 0.3, i + 0.18, f"{o:.0f}%", va="center", fontsize=8, color=charts.TEXT)
    ax.set_yticks(y, labels)
    charts.style(ax, "Discount depth on the latest day", "")
    ax.grid(axis="x", color=charts.GRID)
    ax.grid(axis="y", visible=False)
    ax.legend(frameon=False, fontsize=8, loc="lower right")
    ax.invert_yaxis()
    return charts.save(fig, config.FIGURES / "discounts.png")


def fig_gap(gap: pd.DataFrame) -> str | None:
    if gap.empty or gap["date"].nunique() < 2:
        return None
    fig, ax = charts.figure()
    for i, (model, group) in enumerate(gap.groupby("model")):
        ax.plot(group["date"], group["gap_pct"], color=charts.SLOTS[i % 3 + 4 if i >= 3 else [0, 2, 6][i]],
                linewidth=2, marker="o", markersize=4, label=model)
    ax.axhline(0, color=charts.TEXT_2, linewidth=1)
    charts.style(ax, "Amazon vs Flipkart price gap (% of Flipkart price; above 0 = Amazon dearer)", "%")
    ax.legend(frameon=False, fontsize=8)
    return charts.save(fig, config.FIGURES / "price_gap.png")


# ---- findings -------------------------------------------------------------------

def findings(snap, gap, stats, days) -> list[dict]:
    out = []
    if not snap.empty:
        disc = snap.dropna(subset=["discount_pct"])
        if not disc.empty:
            top = disc.sort_values("discount_pct", ascending=False).iloc[0]
            none = disc[disc["discount_pct"] <= 0]
            out.append({
                "finding": f"Deepest discount: {top['model']} on {top['source']} at "
                           f"{top['discount_pct']:.0f}% below MRP (₹{top['price']:,.0f} vs ₹{top['mrp']:,.0f})."
                           + (f" {len(none)} listing(s) sell at full MRP." if len(none) else ""),
                "evidence": "Latest observed day, listings where the retailer shows an MRP.",
                "recommendation": "Use discount depth, not list price, when comparing promotional intensity "
                                  "between categories.",
            })
        offers = snap.dropna(subset=["offer_saving_pct"])
        if not offers.empty:
            avg = offers["offer_saving_pct"].mean()
            out.append({
                "finding": f"Offers (bank/exchange-linked 'Buy at' prices) cut a further {avg:.1f}% on average "
                           f"across {len(offers)} listings, up to {offers['offer_saving_pct'].max():.1f}%.",
                "evidence": "Difference between the listed price and the 'Buy at' price on each product page.",
                "recommendation": "Track the offer price as its own series: retailers compete on offers "
                                  "while keeping list prices fixed.",
            })
        oos = snap[snap["in_stock"] == False]  # noqa: E712
        if not oos.empty:
            out.append({
                "finding": f"{len(oos)} tracked listing(s) are marked out of stock on the latest day: "
                           + ", ".join(f"{r.model} ({r.source})" for r in oos.itertuples()) + ".",
                "evidence": "schema.org availability on the product page.",
                "recommendation": "Exclude out-of-stock days from price comparisons; a price you cannot buy "
                                  "at is not competitive pressure.",
            })
    if not gap.empty:
        by_model = gap.groupby("model")["gap_pct"].agg(["mean", "size"])
        for model, row in by_model.iterrows():
            side = "Amazon" if row["mean"] < 0 else "Flipkart"
            out.append({
                "finding": f"{model}: {side} was cheaper by {abs(row['mean']):.1f}% on average over "
                           f"{int(row['size'])} day(s) with both prices.",
                "evidence": "Days where both retailers returned a valid price.",
                "recommendation": "Match the cheaper retailer only where the gap exceeds the typical "
                                  "day-to-day move; smaller gaps are noise.",
            })
    else:
        out.append({
            "finding": "No cross-retailer comparison yet: Amazon has not returned a price on a day Flipkart did.",
            "evidence": "Amazon shows a bot challenge to cloud collectors (see the data-quality report).",
            "recommendation": "Run scripts/collect_local.ps1 from a home connection to add Amazon readings.",
        })
    if days >= config.MIN_DAYS_TRENDS and not stats.empty:
        active = stats.sort_values("changes", ascending=False).iloc[0]
        static = stats[stats["changes"] == 0]
        out.append({
            "finding": f"Most actively repriced: {active['model']} on {active['source']} "
                       f"({active['changes']} changes in {active['days']} days). "
                       f"{len(static)} listing(s) did not change price at all.",
            "evidence": "Day-over-day changes in the daily closing price.",
            "recommendation": "Monitor actively repriced listings more often; static ones can be checked daily.",
        })
    return out


def run() -> dict:
    panel = data.daily_panel()
    if panel.empty or not panel["observed"].any():
        result = data.collecting(0, 1, "day", "any pricing insight")
        write_report(result, pd.DataFrame(), [], {}, 0)
        return result
    days = int(panel.loc[panel["observed"], "date"].nunique())
    snap = snapshot(panel)
    gap = gaps(panel)
    stats = change_stats(panel)
    figs = {"price_history": fig_price_history(panel), "discounts": fig_discounts(snap), "gap": fig_gap(gap)}
    found = findings(snap, gap, stats, days)
    result = {
        "status": "ready",
        "days": days,
        "trends": "ready" if days >= config.MIN_DAYS_TRENDS else
        data.collecting(days, config.MIN_DAYS_TRENDS, "days", "trend findings"),
        "listings": int(len(snap)),
        "findings": found,
        "snapshot": snap[["category", "model", "source", "date", "price", "mrp", "offer_price",
                          "discount_pct", "offer_saving_pct", "rating", "review_count", "in_stock"]]
        .assign(date=lambda f: f["date"].dt.strftime("%Y-%m-%d")).round(2).to_dict("records"),
        "figures": {k: v for k, v in figs.items() if v},
    }
    write_report(result, snap, found, figs, days)
    return result


def write_report(result, snap, found, figs, days) -> None:
    lines = ["# Pricing insights", ""]
    if result["status"] != "ready":
        lines += [f"_{result['message']}_"]
    else:
        lines += [
            f"Built from **{days} day(s)** of real prices scraped from Amazon.in and Flipkart "
            f"({result['listings']} listings). Regenerated daily by the analytics workflow.", "",
        ]
        if result["trends"] != "ready":
            lines += [f"> Trend findings unlock at {config.MIN_DAYS_TRENDS} days of data "
                      f"({result['trends']['progress']['pct']:.0f}% there). Snapshot findings below.", ""]
        lines += ["## Key findings", ""]
        for i, f in enumerate(found, 1):
            lines += [f"**{i}. {f['finding']}**  ", f"Evidence: {f['evidence']}  ",
                      f"Recommendation: {f['recommendation']}", ""]
        lines += ["## Latest prices", "",
                  snap[["category", "model", "source", "price", "mrp", "offer_price", "discount_pct",
                        "rating", "in_stock"]].round(1).to_markdown(index=False), ""]
        for key, title in (("price_history", "Price history"), ("discounts", "Discount depth"),
                           ("gap", "Cross-retailer gap")):
            if figs.get(key):
                lines += [f"## {title}", "", f"![{title}](figures/{figs[key]})", ""]
    config.REPORTS.mkdir(parents=True, exist_ok=True)
    (config.REPORTS / "insights.md").write_text("\n".join(lines) + "\n")
