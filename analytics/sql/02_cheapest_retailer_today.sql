-- Question: For each product on the latest day both retailers were observed, which one is cheaper and by how much?
-- Business use: where should a buyer (or our own pricing) look right now?
-- Technique: CTE + MAX(date) per product + CASE.
WITH latest AS (
    SELECT model, MAX(date) AS date FROM v_price_gap GROUP BY model
)
SELECT g.category, g.model, g.date, g.amazon_price, g.flipkart_price,
       CASE WHEN g.gap > 0 THEN 'Flipkart' WHEN g.gap < 0 THEN 'Amazon' ELSE 'Tie' END AS cheaper,
       ABS(g.gap) AS saving, ABS(g.gap_pct) AS saving_pct
FROM v_price_gap g
JOIN latest l USING (model, date)
ORDER BY saving_pct DESC;
