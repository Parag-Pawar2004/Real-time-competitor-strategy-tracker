-- Question: What is the most recent price of every tracked listing, and when was it seen?
-- Business use: the "current prices" table at the top of any pricing dashboard.
-- Technique: ROW_NUMBER() window to pick the newest reading per partition.
WITH ranked AS (
    SELECT p.category, p.model, s.source, r.price, r.mrp, r.rating, r.observed_at,
           ROW_NUMBER() OVER (PARTITION BY r.product_id, r.source_id ORDER BY r.observed_at DESC) AS rn
    FROM fact_price_reading r
    JOIN dim_product p USING (product_id)
    JOIN dim_source  s USING (source_id)
)
SELECT category, model, source, price, mrp, rating, observed_at
FROM ranked
WHERE rn = 1
ORDER BY category, model, source;
