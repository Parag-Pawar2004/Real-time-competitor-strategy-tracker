# Data-science results on real prices

Every module below runs on the scraped data in `data/real/` only. Modules that need more history show their progress instead of results; they switch on automatically as data accumulates (the analytics workflow reruns daily).

## 1. Forecast benchmark (7-day horizon)

> **Collecting data.** Needs 45 days per listing of real data for a 7-day forecast benchmark (on at least 2 listings); has 26. `██████░░░░` 58%

## 2. Explainability (SHAP)

> **Collecting data.** SHAP waits for the forecast benchmark. Needs 45 days per listing of real data for a 7-day forecast benchmark (on at least 2 listings); has 26. `██████░░░░` 58%

## 3. Price elasticity and pricing simulation

> **Collecting data.** Needs 30 days of real data for a price-elasticity estimate; has 26. `█████████░` 87%

## 4. Price-drop events

4 drop events (≥5% below the prior 7-day high) detected so far.

| model     | source   | date       |   prior_7d_high |   price |   drop_pct |
|:----------|:---------|:-----------|----------------:|--------:|-----------:|
| iPhone 16 | Amazon   | 2026-12-26 |           75900 |   71999 |      -5.14 |
| iPhone 16 | Amazon   | 2026-12-27 |           75900 |   71999 |      -5.14 |
| iPhone 16 | Amazon   | 2026-12-28 |           75900 |   71999 |      -5.14 |
| iPhone 16 | Amazon   | 2026-12-31 |           75900 |   71999 |      -5.14 |

**Drop prediction (next 7 days):**

> **Collecting data.** The prediction model needs 30 days and 8 drop events; has 26 days and 4 events. `█████░░░░░` 50%

## 5. Review sentiment and topics

27 review snippets. Average sentiment +0.76; 96% positive, 0% negative. Sentiment vs star rating correlation: 0.27.

![Aspects](figures/review_aspects.png)

| category   | model          |   reviews |   avg_sentiment |   avg_rating |   share_negative |
|:-----------|:---------------|----------:|----------------:|-------------:|-----------------:|
| Earbuds    | AirPods Pro 2  |         3 |           0.897 |        5     |                0 |
| Laptop     | MacBook Air M4 |         3 |           0.865 |        5     |                0 |
| Smartphone | Galaxy S25     |         5 |           0.813 |        5     |                0 |
| Smartphone | iPhone 15      |         6 |           0.635 |        4.833 |                0 |
| Smartphone | iPhone 16      |         3 |           0.732 |        5     |                0 |
| Smartphone | iPhone 17      |         7 |           0.738 |        5     |                0 |

> **Collecting data.** Needs 60 reviews of real data for topic modelling; has 27. `████░░░░░░` 45%
