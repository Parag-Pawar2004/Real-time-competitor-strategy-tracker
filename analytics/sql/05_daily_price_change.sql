-- Question: How much did each listing's price change from its previous observed day?
-- Business use: the raw feed for price-change alerts.
-- Technique: LAG() over each listing's ordered history.
SELECT category, model, source, date, price,
       LAG(price) OVER w AS previous_price,
       price - LAG(price) OVER w AS change,
       ROUND(100.0 * (price - LAG(price) OVER w) / LAG(price) OVER w, 2) AS change_pct
FROM v_daily
WINDOW w AS (PARTITION BY model, source ORDER BY date)
ORDER BY model, source, date;
