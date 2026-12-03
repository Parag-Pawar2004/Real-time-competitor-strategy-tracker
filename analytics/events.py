"""
Price-drop events: detection now, prediction once there are enough of them.

Detection (needs 8 days): a drop event is a day whose price is at least
DROP_THRESHOLD below the listing's highest price of the previous 7 days -
flash sales, competitor responses, festive cuts.

Prediction (needs MIN_DAYS_EVENTS days and MIN_EVENTS events): will this
listing have a drop event in the next 7 days? Features are the leak-free
daily features (features.py). Evaluated on a time split - train on the
first 70% of days, test on the rest - with precision, recall and PR-AUC
reported against the base rate, so a classifier that only learned "events
are rare" is visible as such.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import config, data, features

LOOKAHEAD = 7


def detect(panel: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (model, source), g in panel[panel["observed"]].groupby(["model", "source"]):
        g = g.sort_values("date").set_index("date")["price"]
        prior_high = g.rolling("7D", closed="left").max()
        drop = g / prior_high - 1
        for date, value in drop[drop <= -config.DROP_THRESHOLD].items():
            rows.append({"model": model, "source": source, "date": date.strftime("%Y-%m-%d"),
                         "prior_7d_high": float(prior_high[date]), "price": float(g[date]),
                         "drop_pct": round(100 * float(value), 2)})
    return pd.DataFrame(rows)


def labelled(feat: pd.DataFrame, events: pd.DataFrame) -> pd.DataFrame:
    feat = feat.copy()
    keys = set(zip(events.get("model", []), events.get("source", []),
                   pd.to_datetime(events.get("date", [])), strict=False))
    feat["event_today"] = [int((m, s, d) in keys) for m, s, d in zip(feat["model"], feat["source"], feat["date"],
                                                                     strict=True)]
    out = []
    for _, g in feat.groupby(["model", "source"]):
        g = g.sort_values("date").copy()
        future = g["event_today"][::-1].rolling(LOOKAHEAD, min_periods=1).max()[::-1].shift(-1)
        g["label"] = future
        out.append(g.iloc[:-LOOKAHEAD] if len(g) > LOOKAHEAD else g.iloc[0:0])
    return pd.concat(out).dropna(subset=["label"]) if out else feat.iloc[0:0]


def run() -> dict:
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import average_precision_score, precision_score, recall_score
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    panel = data.daily_panel()
    days = int(panel.loc[panel["observed"], "date"].nunique()) if not panel.empty else 0
    if days < 8:
        return data.collecting(days, 8, "days", "price-drop detection")
    events = detect(panel)
    result = {"status": "ready", "detection": {"events": int(len(events)),
                                                "threshold_pct": 100 * config.DROP_THRESHOLD,
                                                "list": events.tail(25).to_dict("records")}}
    if days < config.MIN_DAYS_EVENTS or len(events) < config.MIN_EVENTS:
        need = data.collecting(min(days / config.MIN_DAYS_EVENTS, len(events) / config.MIN_EVENTS) * 100, 100,
                               "% of required history", "the drop-prediction model")
        need["message"] = (f"The prediction model needs {config.MIN_DAYS_EVENTS} days and {config.MIN_EVENTS} "
                           f"drop events; has {days} days and {len(events)} events.")
        result["prediction"] = need
        return result
    frame = labelled(features.build(panel), events)
    dates = np.sort(frame["date"].unique())
    cut = dates[int(len(dates) * 0.7)]
    train, test = frame[frame["date"] < cut], frame[frame["date"] >= cut]
    if train["label"].nunique() < 2 or test["label"].sum() == 0:
        result["prediction"] = {"status": "collecting",
                                "message": "Events are not yet spread across the training and test periods."}
        return result
    x_tr, x_te = train[features.FEATURES].fillna(0), test[features.FEATURES].fillna(0)
    models = {
        "logistic_regression": make_pipeline(StandardScaler(), LogisticRegression(class_weight="balanced",
                                                                                  max_iter=1000)),
        "gradient_boosting": HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=200,
                                                            class_weight="balanced", random_state=0),
    }
    scores = []
    for name, model in models.items():
        model.fit(x_tr, train["label"])
        proba = model.predict_proba(x_te)[:, 1]
        pred = (proba >= 0.5).astype(int)
        scores.append({"model": name,
                       "precision": round(float(precision_score(test["label"], pred, zero_division=0)), 3),
                       "recall": round(float(recall_score(test["label"], pred, zero_division=0)), 3),
                       "pr_auc": round(float(average_precision_score(test["label"], proba)), 3)})
    base = float(test["label"].mean())
    best = max(scores, key=lambda s: s["pr_auc"])
    result["prediction"] = {
        "status": "ready", "lookahead_days": LOOKAHEAD, "train_until": str(pd.Timestamp(cut).date()),
        "test_rows": int(len(test)), "base_rate": round(base, 3), "models": scores,
        "interpretation": f"Best: {best['model']} with PR-AUC {best['pr_auc']} against a base rate of {base:.2f} "
                          f"({'useful lift' if best['pr_auc'] > 1.5 * base else 'little lift over guessing'}).",
    }
    return result
