-- Question: When did a listing's price fall at least 5% below its highest price of the previous 7 days?
-- Business use: detects flash sales and competitor price cuts; also the label for the event model.
-- Technique: MAX() over a frame that excludes the current row.
WITH framed AS (
    SELECT model, source, date, price,
           MAX(price) OVER (PARTITION BY model, source ORDER BY date
                            ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING) AS prior_7d_high
    FROM v_daily
)
SELECT model, source, date, prior_7d_high, price,
       ROUND(100.0 * (price - prior_7d_high) / prior_7d_high, 2) AS drop_pct
FROM framed
WHERE prior_7d_high IS NOT NULL AND price <= 0.95 * prior_7d_high
ORDER BY date, model;
