-- Question: How are review star ratings distributed per product, and what share is 4 stars or above?
-- Business use: quick sentiment proxy before any NLP.
-- Technique: conditional aggregation across rating buckets.
SELECT p.category, p.model, s.source, COUNT(*) AS reviews,
       ROUND(AVG(r.rating), 2) AS avg_rating,
       SUM(CASE WHEN r.rating >= 4 THEN 1 ELSE 0 END) AS positive,
       SUM(CASE WHEN r.rating <= 2 THEN 1 ELSE 0 END) AS negative,
       ROUND(100.0 * SUM(CASE WHEN r.rating >= 4 THEN 1 ELSE 0 END) / COUNT(*), 1) AS pct_4plus
FROM fact_review r
JOIN dim_product p USING (product_id)
JOIN dim_source  s USING (source_id)
GROUP BY p.category, p.model, s.source
ORDER BY reviews DESC;
