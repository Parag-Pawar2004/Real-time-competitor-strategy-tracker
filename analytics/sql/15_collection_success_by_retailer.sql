-- Question: How reliable is collection per retailer, and what goes wrong when it fails?
-- Business use: data-quality KPI; a pricing dashboard is only as good as its feed.
-- Technique: grouped percentages plus a correlated breakdown by status.
SELECT s.source, a.status, COUNT(*) AS attempts,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (PARTITION BY s.source), 1) AS pct_of_retailer
FROM fact_collection_attempt a
JOIN dim_source s USING (source_id)
GROUP BY s.source, a.status
ORDER BY s.source, attempts DESC;
