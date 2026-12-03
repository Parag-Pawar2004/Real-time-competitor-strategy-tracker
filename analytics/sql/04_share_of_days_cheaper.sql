-- Question: On what share of days was each retailer the cheaper one, per product?
-- Business use: a single "who usually wins on price" number per product.
-- Technique: conditional aggregation (SUM over CASE).
SELECT model,
       COUNT(*) AS days_compared,
       ROUND(100.0 * SUM(CASE WHEN gap < 0 THEN 1 ELSE 0 END) / COUNT(*), 1) AS pct_amazon_cheaper,
       ROUND(100.0 * SUM(CASE WHEN gap > 0 THEN 1 ELSE 0 END) / COUNT(*), 1) AS pct_flipkart_cheaper,
       ROUND(100.0 * SUM(CASE WHEN gap = 0 THEN 1 ELSE 0 END) / COUNT(*), 1) AS pct_equal,
       ROUND(AVG(gap_pct), 2) AS avg_gap_pct
FROM v_price_gap
GROUP BY model
ORDER BY days_compared DESC;
