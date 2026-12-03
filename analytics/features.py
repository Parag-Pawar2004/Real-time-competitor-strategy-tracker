"""Leak-free daily features shared by the forecasting and event models.

Every feature at date t uses only information available at the end of day t.
Gaps of up to two days are forward-filled for modelling (and flagged); longer
gaps end a series segment rather than inventing prices.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import config

FEATURES = [
    "ret_1", "ret_7", "ret_14", "vol_7", "vol_14", "price_vs_max_30", "price_vs_min_30",
    "days_since_change", "discount_pct", "offer_saving_pct", "gap_to_competitor_pct",
    "day_of_week", "day_of_month", "is_month_end", "days_to_sale", "in_sale", "filled",
]


def _sale_windows() -> list[tuple[pd.Timestamp, pd.Timestamp]]:
    path = config.ROOT / "analytics" / "sale_calendar.csv"
    if not path.exists():
        return []
    cal = pd.read_csv(path)
    return [(pd.Timestamp(r.start), pd.Timestamp(r.end)) for r in cal.itertuples()]


def continuous(panel: pd.DataFrame, max_fill: int = 2) -> pd.DataFrame:
    """Per series, forward-fill short gaps and flag them."""
    frames = []
    for _, group in panel.groupby(["model", "source"]):
        group = group.sort_values("date").copy()
        group["filled"] = (~group["observed"]).astype(int)
        for col in ("price", "mrp", "offer_price", "review_count"):
            group[col] = group[col].ffill(limit=max_fill)
        frames.append(group.dropna(subset=["price"]))
    return pd.concat(frames, ignore_index=True) if frames else panel.iloc[0:0]


def build(panel: pd.DataFrame) -> pd.DataFrame:
    frame = continuous(panel)
    if frame.empty:
        return frame
    windows = _sale_windows()
    competitor = frame.pivot_table(index=["model", "date"], columns="source", values="price")
    out = []
    for (model, source), g in frame.groupby(["model", "source"]):
        g = g.sort_values("date").copy()
        logp = np.log(g["price"])
        g["ret_1"] = logp.diff(1)
        g["ret_7"] = logp.diff(7)
        g["ret_14"] = logp.diff(14)
        daily = logp.diff()
        g["vol_7"] = daily.rolling(7, min_periods=4).std()
        g["vol_14"] = daily.rolling(14, min_periods=7).std()
        g["price_vs_max_30"] = g["price"] / g["price"].rolling(30, min_periods=7).max() - 1
        g["price_vs_min_30"] = g["price"] / g["price"].rolling(30, min_periods=7).min() - 1
        changed = (g["price"].diff().fillna(0) != 0).astype(int)
        g["days_since_change"] = changed.groupby(changed.cumsum()).cumcount()
        g["discount_pct"] = np.where(g["mrp"] > 0, (g["mrp"] - g["price"]) / g["mrp"], np.nan)
        g["offer_saving_pct"] = (g["price"] - g["offer_price"]) / g["price"]
        other = [c for c in competitor.columns if c != source]
        if other:
            comp = competitor.loc[model, other[0]] if model in competitor.index.get_level_values(0) else None
            g["gap_to_competitor_pct"] = (
                g["price"].values / g["date"].map(comp).values - 1 if comp is not None else np.nan)
        else:
            g["gap_to_competitor_pct"] = np.nan
        g["day_of_week"] = g["date"].dt.dayofweek
        g["day_of_month"] = g["date"].dt.day
        g["is_month_end"] = (g["day_of_month"] >= 25).astype(int)

        def to_sale(day):
            ahead = [(s - day).days for s, e in windows if e >= day]
            return min([max(d, 0) for d in ahead], default=90)

        g["days_to_sale"] = g["date"].map(to_sale).clip(upper=90)
        g["in_sale"] = (g["days_to_sale"] == 0).astype(int)
        out.append(g)
    return pd.concat(out, ignore_index=True)
