-- Question: What are the longest runs of consecutive failed fetches per listing?
-- Business use: separates a one-off block from a broken selector or dead URL.
-- Technique: gaps-and-islands (difference of two ROW_NUMBER sequences).
WITH ordered AS (
    SELECT p.model, s.source, a.started_at, a.status,
           ROW_NUMBER() OVER (PARTITION BY a.product_id, a.source_id ORDER BY a.started_at)
         - ROW_NUMBER() OVER (PARTITION BY a.product_id, a.source_id, (a.status = 'ok') ORDER BY a.started_at) AS island
    FROM fact_collection_attempt a
    JOIN dim_product p USING (product_id)
    JOIN dim_source  s USING (source_id)
)
SELECT model, source, COUNT(*) AS consecutive_failures,
       MIN(started_at) AS from_run, MAX(started_at) AS to_run,
       GROUP_CONCAT(DISTINCT status) AS statuses
FROM ordered
WHERE status <> 'ok'
GROUP BY model, source, island
ORDER BY consecutive_failures DESC
LIMIT 20;
