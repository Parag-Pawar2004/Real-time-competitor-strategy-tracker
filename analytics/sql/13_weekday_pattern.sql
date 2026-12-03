-- Question: Do prices differ by day of week?
-- Business use: tests the folk belief that prices drop on weekends.
-- Technique: each day's price indexed to its listing's mean, then averaged by weekday.
WITH indexed AS (
    SELECT d.model, d.source, dd.day_of_week, dd.day_name,
           100.0 * d.price / AVG(d.price) OVER (PARTITION BY d.model, d.source) AS price_index
    FROM v_daily d JOIN dim_date dd ON dd.date = d.date
)
SELECT day_of_week, day_name, COUNT(*) AS observations, ROUND(AVG(price_index), 2) AS avg_price_index
FROM indexed
GROUP BY day_of_week, day_name
ORDER BY day_of_week;
