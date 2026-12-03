"""Load the real dataset and shape it into the panels the analyses use."""

from __future__ import annotations

import hashlib

import numpy as np
import pandas as pd

from . import config


def _read(path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    return pd.read_csv(path)


def load_observations() -> pd.DataFrame:
    """Accepted readings, typed, with an IST timestamp and date."""
    frame = _read(config.OBSERVATIONS)
    if frame.empty:
        return pd.DataFrame(columns=[
            "observed_at", "category", "model", "variant", "source", "price", "mrp",
            "rating", "review_count", "in_stock", "date", "product",
        ])
    frame["observed_at"] = pd.to_datetime(frame["observed_at"], utc=True).dt.tz_convert(config.TIMEZONE)
    frame["date"] = frame["observed_at"].dt.tz_localize(None).dt.normalize()
    for col in ("price", "mrp", "rating", "review_count", "offer_price"):
        if col not in frame:
            frame[col] = np.nan
        frame[col] = pd.to_numeric(frame[col], errors="coerce")
    frame["in_stock"] = frame["in_stock"].map({"True": True, "False": False, True: True, False: False})
    frame["product"] = frame["model"]
    return frame.sort_values("observed_at").reset_index(drop=True)


def load_runs() -> pd.DataFrame:
    frame = _read(config.RUNS)
    if frame.empty:
        return frame
    frame["started_at"] = pd.to_datetime(frame["started_at"], utc=True).dt.tz_convert(config.TIMEZONE)
    frame["date"] = frame["started_at"].dt.tz_localize(None).dt.normalize()
    return frame


def load_reviews() -> pd.DataFrame:
    return _read(config.REVIEWS)


def load_legacy() -> pd.DataFrame:
    return _read(config.LEGACY)


def daily_panel(obs: pd.DataFrame | None = None) -> pd.DataFrame:
    """One row per (product, source, IST day): the day's last price.

    Days with no accepted reading are present with NaN price (`observed` =
    False) rather than forward-filled, so gaps stay visible. Analyses that
    need a continuous series fill explicitly and say so.
    """
    obs = load_observations() if obs is None else obs
    if obs.empty:
        return pd.DataFrame(columns=["category", "model", "source", "date", "price", "mrp",
                                     "rating", "review_count", "readings", "observed"])
    daily = (
        obs.sort_values("observed_at")
        .groupby(["category", "model", "source", "date"], as_index=False)
        .agg(price=("price", "last"), day_low=("price", "min"), mrp=("mrp", "last"),
             offer_price=("offer_price", "last"), in_stock=("in_stock", "last"),
             rating=("rating", "last"), review_count=("review_count", "last"),
             readings=("price", "size"))
    )
    frames = []
    for (category, model, source), group in daily.groupby(["category", "model", "source"]):
        full = pd.date_range(group["date"].min(), group["date"].max(), freq="D")
        group = group.set_index("date").reindex(full).rename_axis("date").reset_index()
        group[["category", "model", "source"]] = category, model, source
        group["readings"] = group["readings"].fillna(0).astype(int)
        frames.append(group)
    panel = pd.concat(frames, ignore_index=True)
    panel["observed"] = panel["price"].notna()
    return panel


def wide_prices(panel: pd.DataFrame) -> pd.DataFrame:
    """Date x (model, source) matrix of daily prices."""
    if panel.empty:
        return pd.DataFrame()
    return panel.pivot_table(index="date", columns=["model", "source"], values="price")


def days_per_series(panel: pd.DataFrame) -> pd.Series:
    if panel.empty:
        return pd.Series(dtype=int)
    return panel[panel["observed"]].groupby(["model", "source"])["date"].nunique()


def fingerprint() -> dict:
    """SHA-256 of each data file: the dataset version every result is tied to."""
    out = {}
    for path in (config.OBSERVATIONS, config.RUNS, config.REVIEWS):
        if path.exists():
            out[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()[:16]
    return out


def collecting(have: float, need: float, unit: str, what: str) -> dict:
    """Standard 'not enough real data yet' result."""
    have = float(np.nan_to_num(have))
    return {
        "status": "collecting",
        "progress": {"have": round(have, 1), "need": need, "unit": unit,
                     "pct": round(min(100.0, 100 * have / need), 1) if need else 100.0},
        "message": f"Needs {need:g} {unit} of real data for {what}; has {have:g}.",
    }
