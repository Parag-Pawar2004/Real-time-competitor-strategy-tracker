"""
Price elasticity from real data, and a pricing-policy simulation.

Retailers don't publish sales, so demand is proxied by *new ratings per day*
(the daily increase in a listing's public rating count). Rating volume tracks
purchase volume closely enough to compare relative demand across price
levels; it is a proxy, and every number here is labelled as one.

Model (OLS, heteroscedasticity-robust errors):
    log(1 + new_ratings) = b * log(price) + listing effects + weekday effects
b is the elasticity: a 1% price cut changes rating volume by about -b %.

Simulation: for each listing, expected change in revenue proxy (price x
demand) under candidate prices - hold, -5%, +5%, match the other retailer -
drawing b from its estimated sampling distribution so each answer comes with
a 90% interval.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import config, data


def demand_frame(panel: pd.DataFrame) -> pd.DataFrame:
    frames = []
    for _, g in panel[panel["observed"]].groupby(["model", "source"]):
        g = g.sort_values("date").copy()
        gap_days = g["date"].diff().dt.days
        g["new_ratings"] = g["review_count"].diff() / gap_days
        frames.append(g)
    frame = pd.concat(frames) if frames else panel.iloc[0:0]
    frame = frame[(frame["new_ratings"] >= 0) & frame["price"].notna()]
    frame["listing"] = frame["model"] + " | " + frame["source"]
    frame["dow"] = frame["date"].dt.dayofweek
    return frame


def run(rng=np.random.default_rng(0)) -> dict:
    import statsmodels.formula.api as smf

    panel = data.daily_panel()
    days = int(panel.loc[panel["observed"], "date"].nunique()) if not panel.empty else 0
    if days < config.MIN_DAYS_ELASTICITY:
        return data.collecting(days, config.MIN_DAYS_ELASTICITY, "days", "a price-elasticity estimate")
    frame = demand_frame(panel)
    levels = frame.groupby("listing")["price"].nunique()
    varied = levels[levels >= config.MIN_PRICE_LEVELS].index
    frame = frame[frame["listing"].isin(varied)]
    if len(varied) < 2:
        return {**data.collecting(len(varied), 2, "listings with 3+ distinct prices", "elasticity"),
                "message": "Prices have not varied enough yet: elasticity needs listings whose price "
                           f"took at least {config.MIN_PRICE_LEVELS} different values."}
    fit = smf.ols("np.log1p(new_ratings) ~ np.log(price) + C(listing) + C(dow)", data=frame).fit(cov_type="HC1")
    beta, se = float(fit.params["np.log(price)"]), float(fit.bse["np.log(price)"])
    draws = rng.normal(beta, se, 2000)

    latest = panel[panel["observed"]].sort_values("date").groupby(["model", "source"]).tail(1)
    sims = []
    for row in latest.itertuples():
        other = latest[(latest["model"] == row.model) & (latest["source"] != row.source)]
        candidates = {"hold": row.price, "cut 5%": row.price * 0.95, "raise 5%": row.price * 1.05}
        if not other.empty:
            candidates["match other retailer"] = float(other["price"].iloc[0])
        for name, price in candidates.items():
            ratio = price / row.price
            change = ratio * ratio ** draws - 1  # revenue proxy: p*q, q ~ p^b
            sims.append({"listing": f"{row.model} ({row.source})", "policy": name, "price": round(price),
                         "revenue_change_pct": round(100 * float(np.median(change)), 2),
                         "ci90": [round(100 * float(np.percentile(change, 5)), 2),
                                  round(100 * float(np.percentile(change, 95)), 2)]})
    return {
        "status": "ready", "elasticity": round(beta, 3), "std_error": round(se, 3),
        "ci95": [round(beta - 1.96 * se, 3), round(beta + 1.96 * se, 3)],
        "p_value": round(float(fit.pvalues["np.log(price)"]), 4), "observations": int(fit.nobs),
        "listings": list(varied),
        "interpretation": (
            f"A 1% price cut is associated with a {abs(beta):.2f}% {'rise' if beta < 0 else 'fall'} in daily "
            f"rating volume (95% CI {beta - 1.96 * se:.2f} to {beta + 1.96 * se:.2f}). "
            + ("Demand is elastic: price cuts grow revenue." if beta < -1 else
               "Demand is inelastic in this range: cuts lose more margin than they gain in volume."
               if -1 <= beta < 0 else "No negative price effect detected; treat with caution.")),
        "demand_proxy": "daily increase in public rating count",
        "simulation": sims,
    }
