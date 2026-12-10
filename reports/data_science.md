# Data-science results on real prices

Every module below runs on the scraped data in `data/real/` only. Modules that need more history show their progress instead of results; they switch on automatically as data accumulates (the analytics workflow reruns daily).

## 1. Forecast benchmark (7-day horizon)

> **Collecting data.** Needs 45 days per listing of real data for a 7-day forecast benchmark (on at least 2 listings); has 6. `█░░░░░░░░░` 13%

## 2. Explainability (SHAP)

> **Collecting data.** SHAP waits for the forecast benchmark. Needs 45 days per listing of real data for a 7-day forecast benchmark (on at least 2 listings); has 6. `█░░░░░░░░░` 13%

## 3. Price elasticity and pricing simulation

> **Collecting data.** Needs 30 days of real data for a price-elasticity estimate; has 6. `██░░░░░░░░` 20%

## 4. Price-drop events

> **Collecting data.** Needs 8 days of real data for price-drop detection; has 6. `████████░░` 75%

## 5. Review sentiment and topics

> **Collecting data.** Needs 20 reviews of real data for sentiment analysis; has 18. `█████████░` 90%
