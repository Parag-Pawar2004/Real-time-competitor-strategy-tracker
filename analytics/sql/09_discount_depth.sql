-- Question: How deep is the current discount from MRP on each listing, where MRP is shown?
-- Business use: discount depth is the lever retailers advertise; compares promotional intensity.
-- Technique: filtering NULLs, ratio arithmetic, latest-row selection.
WITH latest AS (
    SELECT model, source, MAX(date) AS date FROM v_daily WHERE mrp IS NOT NULL GROUP BY model, source
)
SELECT d.category, d.model, d.source, d.date, d.mrp, d.price,
       ROUND(100.0 * (d.mrp - d.price) / d.mrp, 1) AS discount_pct
FROM v_daily d
JOIN latest l USING (model, source, date)
ORDER BY discount_pct DESC;
