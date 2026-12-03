-- Question: Do listings gain ratings faster on days their price is lower?
-- Business use: rating-count growth is a public proxy for sales volume; this is the raw input to the elasticity model.
-- Technique: LAG() on two measures, then bucketed comparison.
WITH daily AS (
    SELECT model, source, date, price, review_count,
           review_count - LAG(review_count) OVER w AS new_ratings,
           price - LAG(price) OVER w AS price_change
    FROM v_daily
    WINDOW w AS (PARTITION BY model, source ORDER BY date)
)
SELECT model, source,
       CASE WHEN price_change < 0 THEN 'price fell' WHEN price_change > 0 THEN 'price rose' ELSE 'unchanged' END AS price_move,
       COUNT(*) AS days, ROUND(AVG(new_ratings), 1) AS avg_new_ratings_per_day
FROM daily
WHERE new_ratings IS NOT NULL AND new_ratings >= 0
GROUP BY model, source, price_move
ORDER BY model, source, price_move;
