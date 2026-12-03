"""Paths and the data-sufficiency rules every module is gated on."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data" / "real"
OBSERVATIONS = DATA_DIR / "observations.csv"
RUNS = DATA_DIR / "runs.csv"
REVIEWS = DATA_DIR / "reviews.csv"
LEGACY = DATA_DIR / "legacy_2025.csv"

REPORTS = ROOT / "reports"
FIGURES = REPORTS / "figures"
BI_EXPORTS = ROOT / "bi" / "exports"
WAREHOUSE = ROOT / "bi" / "warehouse.db"
SITE = ROOT / "site"
REGISTRY = ROOT / "models" / "registry.json"
MLFLOW_DIR = ROOT / "mlruns"   # local experiment store, not committed

# Indian retail: a "day" is an IST calendar day.
TIMEZONE = "Asia/Kolkata"

# ---- Minimum real data before a method is run --------------------------------
# These are deliberately conservative. A forecast benchmark on two weeks of
# prices, or an elasticity from a handful of price levels, produces numbers
# that look precise and mean nothing. Below the bar, a module reports
# progress instead of results.
MIN_DAYS_TRENDS = 7            # change frequency, volatility, trend charts
MIN_DAYS_FORECAST = 45         # per series: 30-day warm-up + >=3 backtest folds
MIN_SERIES_FORECAST = 2
FORECAST_HORIZON = 7           # days ahead
MIN_DAYS_ELASTICITY = 30
MIN_PRICE_LEVELS = 3           # distinct prices per series for elasticity
MIN_DAYS_EVENTS = 30
MIN_EVENTS = 8                 # price-drop events needed to train the classifier
DROP_THRESHOLD = 0.05          # a "price drop event": >=5% below the 7-day median
MIN_REVIEWS_SENTIMENT = 20
MIN_REVIEWS_TOPICS = 60
