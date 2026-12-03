"""
Forecast benchmark on real prices: which method predicts the price
FORECAST_HORIZON days ahead best, scored on the same rolling-origin backtest.

Models
  naive            tomorrow's price = today's (the bar every model must clear)
  seasonal_naive   price 7 days ago
  drift            extends each series' recent average daily change
  ets              damped-trend exponential smoothing (statsmodels), per series
  sarimax          SARIMAX(1,1,1) on log price, per series
  lightgbm         one gradient-boosted model across all series (features.py)
  random_forest    same features, bagged trees

Backtest: expanding window, never shuffled. At each origin t (from day 30 on)
every model sees data up to t and predicts the price at t+h. Error is in
rupees (MAE), percent (MAPE) and relative to naive (MASE < 1 beats naive).
A paired bootstrap on the per-origin errors gives a 90% interval for each
model's improvement over naive, so "wins" that are noise are labelled as such.

LSTM / deep models are left out on purpose: with a few hundred daily points
per series they overfit and lose to the baselines; the benchmark says so
rather than including a model that cannot be trained honestly.
"""

from __future__ import annotations

import warnings

import numpy as np
import pandas as pd

from . import config, data, features

H = config.FORECAST_HORIZON
WARMUP = 30
REFIT_EVERY = 7


def _stat_forecast(kind: str, history: np.ndarray) -> float:
    from statsmodels.tsa.holtwinters import ExponentialSmoothing
    from statsmodels.tsa.statespace.sarimax import SARIMAX

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        if np.ptp(history) == 0:
            return float(history[-1])
        if kind == "ets":
            fit = ExponentialSmoothing(history, trend="add", damped_trend=True).fit()
            return float(fit.forecast(H)[-1])
        fit = SARIMAX(np.log(history), order=(1, 1, 1)).fit(disp=False)
        return float(np.exp(fit.forecast(H)[-1]))


def _tree_model(kind: str):
    if kind == "lightgbm":
        from lightgbm import LGBMRegressor
        return LGBMRegressor(n_estimators=200, learning_rate=0.05, num_leaves=15, min_child_samples=10,
                             subsample=0.8, subsample_freq=1, colsample_bytree=0.8, verbose=-1, random_state=0)
    from sklearn.ensemble import RandomForestRegressor
    return RandomForestRegressor(n_estimators=300, min_samples_leaf=5, random_state=0, n_jobs=-1)


def eligible_series(panel: pd.DataFrame) -> list[tuple[str, str]]:
    counts = data.days_per_series(panel)
    return [k for k, v in counts.items() if v >= config.MIN_DAYS_FORECAST]


def backtest(feat: pd.DataFrame, series: list[tuple[str, str]]) -> pd.DataFrame:
    feat = feat.copy()
    feat["target"] = feat.groupby(["model", "source"])["price"].shift(-H)
    feat["y"] = np.log(feat["target"] / feat["price"])  # anchored target: log return to t+h
    feat = feat[feat.set_index(["model", "source"]).index.isin(series)]
    dates = sorted(feat["date"].unique())
    records = []
    trees = {k: None for k in ("lightgbm", "random_forest")}
    stat_cache: dict = {}
    for i, origin in enumerate(dates[WARMUP:]):
        today = feat[feat["date"] == origin].dropna(subset=["target"])
        if today.empty:
            continue
        train = feat[(feat["date"] <= origin - pd.Timedelta(days=H))].dropna(subset=["y"])
        if i % REFIT_EVERY == 0 and len(train) >= 40:
            for kind in trees:
                model = _tree_model(kind)
                model.fit(train[features.FEATURES].fillna(-999), train["y"])
                trees[kind] = model
        for row in today.itertuples():
            hist = feat[(feat["model"] == row.model) & (feat["source"] == row.source) & (feat["date"] <= origin)]
            prices = hist["price"].to_numpy()
            preds = {"naive": prices[-1],
                     "seasonal_naive": prices[-7] if len(prices) >= 7 else prices[-1],
                     "drift": prices[-1] * np.exp(H * np.mean(np.diff(np.log(prices[-15:]))))}
            for kind in ("ets", "sarimax"):
                key = (kind, row.model, row.source)
                if i % REFIT_EVERY == 0 or key not in stat_cache:
                    stat_cache[key] = (_stat_forecast(kind, prices), prices[-1])
                fc, anchor = stat_cache[key]
                preds[kind] = fc * prices[-1] / anchor  # re-anchor between refits
            x = pd.DataFrame([{f: getattr(row, f) for f in features.FEATURES}]).fillna(-999)
            for kind, model in trees.items():
                if model is not None:
                    preds[kind] = prices[-1] * float(np.exp(model.predict(x)[0]))
            for name, pred in preds.items():
                records.append({"origin": origin, "model": row.model, "source": row.source, "method": name,
                                "pred": float(pred), "actual": float(row.target), "anchor": float(prices[-1])})
    return pd.DataFrame(records)


def leaderboard(bt: pd.DataFrame, rng=np.random.default_rng(0)) -> pd.DataFrame:
    bt = bt.copy()
    bt["abs_err"] = (bt["pred"] - bt["actual"]).abs()
    bt["ape"] = 100 * bt["abs_err"] / bt["actual"]
    key = ["origin", "model", "source"]
    naive = bt[bt["method"] == "naive"].set_index(key)["abs_err"]
    rows = []
    for method, g in bt.groupby("method"):
        g = g.set_index(key)
        common = g.index.intersection(naive.index)
        diff = (naive.loc[common] - g.loc[common, "abs_err"]).to_numpy()
        boots = [rng.choice(diff, len(diff)).mean() for _ in range(500)] if len(diff) else [0]
        mae = g["abs_err"].mean()
        rows.append({
            "method": method, "forecasts": len(g), "mae_rupees": round(mae, 1),
            "mape_pct": round(g["ape"].mean(), 3),
            "mase": round(mae / naive.loc[common].mean(), 3) if naive.loc[common].mean() > 0 else np.nan,
            "gain_vs_naive_rupees": round(float(np.mean(diff)), 1) if len(diff) else 0.0,
            "gain_ci90": [round(float(np.percentile(boots, 5)), 1), round(float(np.percentile(boots, 95)), 1)],
        })
    board = pd.DataFrame(rows).sort_values("mae_rupees").reset_index(drop=True)
    board["beats_naive"] = board["gain_ci90"].map(lambda ci: ci[0] > 0)
    return board


def run(return_model: bool = False):
    panel = data.daily_panel()
    series = eligible_series(panel)
    have = float(data.days_per_series(panel).max()) if not panel.empty else 0.0
    if len(series) < config.MIN_SERIES_FORECAST:
        result = data.collecting(have, config.MIN_DAYS_FORECAST, "days per listing",
                                 f"a {H}-day forecast benchmark (on at least {config.MIN_SERIES_FORECAST} listings)")
        return (result, None, None) if return_model else result
    feat = features.build(panel)
    bt = backtest(feat, series)
    board = leaderboard(bt)
    winner = board.iloc[0]
    flat_share = float((bt[bt["method"] == "naive"]["pred"] == bt[bt["method"] == "naive"]["actual"]).mean())
    result = {
        "status": "ready", "horizon_days": H, "series": [f"{m} ({s})" for m, s in series],
        "origins": int(bt["origin"].nunique()), "leaderboard": board.to_dict("records"),
        "winner": winner["method"], "winner_beats_naive": bool(winner["beats_naive"]),
        "share_unchanged_after_h": round(flat_share, 3),
        "interpretation": (
            f"{winner['method']} has the lowest error (₹{winner['mae_rupees']:,.0f} MAE, "
            f"MASE {winner['mase']}). " + (
                "Its gain over naive is statistically clear (90% CI above zero)."
                if winner["beats_naive"] else
                "No model beats 'price stays the same' with confidence: "
                f"{flat_share:.0%} of prices were unchanged {H} days later, so persistence is hard to beat.")),
    }
    model = None
    if return_model:
        train = feat.copy()
        train["y"] = np.log(train.groupby(["model", "source"])["price"].shift(-H) / train["price"])
        train = train.dropna(subset=["y"])
        model = _tree_model("lightgbm").fit(train[features.FEATURES].fillna(-999), train["y"])
        return result, model, feat
    return result
