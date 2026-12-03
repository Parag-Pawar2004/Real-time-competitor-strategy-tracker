"""
Build a small star-schema warehouse (SQLite) from the real data, and export
BI-ready tables for Power BI / Tableau / Looker Studio.

    fact_price_reading      every accepted reading
    fact_daily_price        one row per listing per IST day (gaps kept)
    fact_collection_attempt every fetch attempt, failures included
    fact_review             review snippets
    dim_product, dim_source, dim_date (with sale-event flags)

The warehouse file is rebuilt from data/real on every run and not committed;
the CSV exports in bi/exports are.
"""

from __future__ import annotations

import sqlite3

import pandas as pd

from . import config, data

SALE_CALENDAR = config.ROOT / "analytics" / "sale_calendar.csv"


def _dim_date(dates: pd.Series) -> pd.DataFrame:
    if dates.empty:
        return pd.DataFrame(columns=["date"])
    span = pd.date_range(dates.min(), max(dates.max(), dates.min()), freq="D")
    frame = pd.DataFrame({"date": span})
    frame["year"] = frame["date"].dt.year
    frame["month"] = frame["date"].dt.month
    frame["month_name"] = frame["date"].dt.strftime("%b")
    frame["iso_week"] = frame["date"].dt.isocalendar().week.astype(int)
    frame["day_of_week"] = frame["date"].dt.dayofweek
    frame["day_name"] = frame["date"].dt.strftime("%a")
    frame["is_weekend"] = (frame["day_of_week"] >= 5).astype(int)
    frame["is_month_end"] = (frame["date"].dt.day >= 25).astype(int)
    frame["sale_event"] = ""
    if SALE_CALENDAR.exists():
        for event in pd.read_csv(SALE_CALENDAR).itertuples():
            mask = frame["date"].between(pd.Timestamp(event.start), pd.Timestamp(event.end))
            frame.loc[mask, "sale_event"] = event.event
    frame["is_sale"] = (frame["sale_event"] != "").astype(int)
    frame["date"] = frame["date"].dt.strftime("%Y-%m-%d")
    return frame


def build() -> dict:
    obs = data.load_observations()
    runs = data.load_runs()
    reviews = data.load_reviews()
    panel = data.daily_panel(obs)

    listings = pd.concat([
        obs[["category", "model", "variant"]] if not obs.empty else pd.DataFrame(),
        runs[["category", "model"]] if not runs.empty else pd.DataFrame(),
    ]).drop_duplicates(["model"]).reset_index(drop=True)
    if "variant" not in listings:
        listings["variant"] = ""
    listings.insert(0, "product_id", range(1, len(listings) + 1))
    dim_product = listings[["product_id", "category", "model", "variant"]]
    sources = sorted(set(obs.get("source", pd.Series(dtype=str))) | set(runs.get("source", pd.Series(dtype=str))))
    dim_source = pd.DataFrame({"source_id": range(1, len(sources) + 1), "source": sources})
    pid = dict(zip(dim_product["model"], dim_product["product_id"], strict=True))
    sid = dict(zip(dim_source["source"], dim_source["source_id"], strict=True))

    def keyed(frame: pd.DataFrame) -> pd.DataFrame:
        frame = frame.copy()
        frame.insert(0, "source_id", frame["source"].map(sid))
        frame.insert(0, "product_id", frame["model"].map(pid))
        return frame

    tables = {"dim_product": dim_product, "dim_source": dim_source}
    all_dates = pd.concat([
        panel["date"] if not panel.empty else pd.Series(dtype="datetime64[ns]"),
        runs["date"] if not runs.empty else pd.Series(dtype="datetime64[ns]"),
    ])
    tables["dim_date"] = _dim_date(all_dates)

    if not obs.empty:
        fact = keyed(obs)
        fact["observed_at"] = fact["observed_at"].dt.strftime("%Y-%m-%dT%H:%M:%S%z")
        fact["date"] = fact["date"].dt.strftime("%Y-%m-%d")
        tables["fact_price_reading"] = fact[["product_id", "source_id", "observed_at", "date", "price", "mrp",
                                             "rating", "review_count", "in_stock", "method"]]
        daily = keyed(panel)
        daily["date"] = daily["date"].dt.strftime("%Y-%m-%d")
        tables["fact_daily_price"] = daily[["product_id", "source_id", "date", "price", "day_low", "mrp",
                                            "rating", "review_count", "readings", "observed"]]
    else:
        tables["fact_price_reading"] = pd.DataFrame(columns=["product_id", "source_id", "observed_at", "date",
                                                             "price", "mrp", "rating", "review_count", "in_stock", "method"])
        tables["fact_daily_price"] = pd.DataFrame(columns=["product_id", "source_id", "date", "price", "day_low",
                                                           "mrp", "rating", "review_count", "readings", "observed"])
    if not runs.empty:
        attempts = keyed(runs)
        attempts["started_at"] = attempts["started_at"].dt.strftime("%Y-%m-%dT%H:%M:%S%z")
        attempts["date"] = attempts["date"].dt.strftime("%Y-%m-%d")
        tables["fact_collection_attempt"] = attempts[["run_id", "product_id", "source_id", "started_at", "date",
                                                      "status", "http_status", "price", "method", "message"]]
    else:
        tables["fact_collection_attempt"] = pd.DataFrame(columns=["run_id", "product_id", "source_id", "started_at",
                                                                  "date", "status", "http_status", "price", "method", "message"])
    if not reviews.empty:
        tables["fact_review"] = keyed(reviews)[["review_id", "product_id", "source_id", "first_seen_at",
                                                "rating", "title", "text", "review_date"]]
    else:
        tables["fact_review"] = pd.DataFrame(columns=["review_id", "product_id", "source_id", "first_seen_at",
                                                      "rating", "title", "text", "review_date"])

    config.WAREHOUSE.parent.mkdir(parents=True, exist_ok=True)
    if config.WAREHOUSE.exists():
        config.WAREHOUSE.unlink()
    with sqlite3.connect(config.WAREHOUSE) as connection:
        for name, frame in tables.items():
            frame.to_sql(name, connection, index=False)
        connection.executescript((config.ROOT / "analytics" / "sql" / "_views.sql").read_text())

    config.BI_EXPORTS.mkdir(parents=True, exist_ok=True)
    for name, frame in tables.items():
        frame.to_csv(config.BI_EXPORTS / f"{name}.csv", index=False)
    return {name: int(len(frame)) for name, frame in tables.items()}
