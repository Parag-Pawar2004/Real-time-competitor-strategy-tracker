-- Question: Which listings have the most volatile prices?
-- Business use: volatile listings need tighter monitoring and wider forecast intervals.
-- Technique: standard deviation from E[x^2] - E[x]^2 (SQLite has no STDEV), coefficient of variation.
SELECT model, source,
       COUNT(*) AS days,
       ROUND(AVG(price), 0) AS mean_price,
       MIN(price) AS min_price, MAX(price) AS max_price,
       ROUND(SQRT(MAX(AVG(price * price) - AVG(price) * AVG(price), 0)), 0) AS std_price,
       ROUND(100.0 * SQRT(MAX(AVG(price * price) - AVG(price) * AVG(price), 0)) / AVG(price), 2) AS cv_pct
FROM v_daily
GROUP BY model, source
HAVING COUNT(*) >= 2
ORDER BY cv_pct DESC;
