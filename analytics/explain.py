"""
Explainability: SHAP values for the LightGBM forecaster trained on real data.

Gives (1) global importance - mean |SHAP| per feature - and (2) for each
listing's latest forecast, the three features that pushed it up or down most.
Runs only when the forecast benchmark has enough data.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import charts, config, features, forecasting

READABLE = {
    "ret_1": "1-day price change", "ret_7": "7-day price change", "ret_14": "14-day price change",
    "vol_7": "7-day volatility", "vol_14": "14-day volatility",
    "price_vs_max_30": "price vs 30-day high", "price_vs_min_30": "price vs 30-day low",
    "days_since_change": "days since last change", "discount_pct": "discount from MRP",
    "offer_saving_pct": "offer saving", "gap_to_competitor_pct": "gap to other retailer",
    "day_of_week": "day of week", "day_of_month": "day of month", "is_month_end": "month end",
    "days_to_sale": "days to next sale", "in_sale": "inside a sale window", "filled": "gap-filled day",
}


def run(forecast_result=None, model=None, feat=None) -> dict:
    if model is None:
        forecast_result, model, feat = forecasting.run(return_model=True)
    if forecast_result.get("status") != "ready" or model is None:
        return {**forecast_result, "message": "SHAP waits for the forecast benchmark. "
                + forecast_result.get("message", "")}
    import shap

    x = feat[features.FEATURES].fillna(-999)
    values = shap.TreeExplainer(model).shap_values(x)
    importance = (pd.Series(np.abs(values).mean(axis=0), index=features.FEATURES)
                  .sort_values(ascending=False))

    fig, ax = charts.figure(7, 0.32 * len(importance) + 1.2)
    top = importance.iloc[::-1]
    ax.barh([READABLE[f] for f in top.index], top.values * 100, color=charts.SLOTS[0], height=0.6)
    charts.style(ax, f"What drives the {config.FORECAST_HORIZON}-day forecast (mean |SHAP|, % log-return)")
    ax.grid(axis="x", color=charts.GRID)
    ax.grid(axis="y", visible=False)
    figure = charts.save(fig, config.FIGURES / "shap_importance.png")

    latest = feat.sort_values("date").groupby(["model", "source"]).tail(1)
    local = []
    for idx, row in latest.iterrows():
        contrib = pd.Series(values[feat.index.get_loc(idx)], index=features.FEATURES)
        strongest = contrib.abs().sort_values(ascending=False).index[:3]
        local.append({
            "listing": f"{row['model']} ({row['source']})",
            "predicted_change_pct": round(100 * (np.exp(model.predict(x.loc[[idx]])[0]) - 1), 2),
            "drivers": [{"feature": READABLE[f], "effect_pct": round(100 * contrib[f], 2)} for f in strongest],
        })
    return {"status": "ready", "importance": {READABLE[k]: round(float(v), 5) for k, v in importance.items()},
            "latest_explanations": local, "figure": figure}
