-- Question: How often does each retailer reprice each product?
-- Business use: separates actively managed listings from "set and forget" ones.
-- Technique: LAG() in a CTE, then aggregation of the change flags.
WITH moves AS (
    SELECT model, source, date, price,
           CASE WHEN price <> LAG(price) OVER (PARTITION BY model, source ORDER BY date) THEN 1 ELSE 0 END AS changed
    FROM v_daily
)
SELECT model, source,
       COUNT(*) AS days_observed,
       SUM(changed) AS price_changes,
       ROUND(1.0 * SUM(changed) / NULLIF(COUNT(*) - 1, 0), 3) AS changes_per_day,
       ROUND(1.0 * (COUNT(*) - 1) / NULLIF(SUM(changed), 0), 1) AS avg_days_between_changes
FROM moves
GROUP BY model, source
ORDER BY changes_per_day DESC;
