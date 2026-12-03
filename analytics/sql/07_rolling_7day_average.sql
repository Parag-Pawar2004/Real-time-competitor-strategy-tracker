-- Question: What is each listing's 7-day rolling average price, and how far is today's price from it?
-- Business use: smooths noise; a price well below its rolling average is a deal.
-- Technique: AVG() with a ROWS frame (6 PRECEDING to CURRENT ROW).
SELECT model, source, date, price,
       ROUND(AVG(price) OVER w, 0) AS rolling_7d_avg,
       COUNT(price) OVER w AS days_in_window,
       ROUND(100.0 * (price - AVG(price) OVER w) / AVG(price) OVER w, 2) AS pct_vs_rolling
FROM v_daily
WINDOW w AS (PARTITION BY model, source ORDER BY date ROWS BETWEEN 6 PRECEDING AND CURRENT ROW)
ORDER BY model, source, date;
