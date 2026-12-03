-- Question: What is the lowest price ever seen for each listing, when, and how far is the current price above it?
-- Business use: "is now a good time to buy?" and how much headroom a price cut has.
-- Technique: two ranked CTEs (lowest, newest) joined back together.
WITH lowest AS (
    SELECT model, source, price AS lowest_price, date AS lowest_on,
           ROW_NUMBER() OVER (PARTITION BY model, source ORDER BY price, date) AS rn
    FROM v_daily
), newest AS (
    SELECT model, source, price AS current_price,
           ROW_NUMBER() OVER (PARTITION BY model, source ORDER BY date DESC) AS rn
    FROM v_daily
)
SELECT l.model, l.source, l.lowest_price, l.lowest_on, n.current_price,
       ROUND(100.0 * (n.current_price - l.lowest_price) / l.lowest_price, 2) AS pct_above_lowest
FROM lowest l JOIN newest n USING (model, source)
WHERE l.rn = 1 AND n.rn = 1
ORDER BY pct_above_lowest DESC;
