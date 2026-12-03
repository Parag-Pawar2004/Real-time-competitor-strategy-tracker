-- Question: How have prices moved per category since tracking began (first day = 100)?
-- Business use: one comparable line per category for an executive summary.
-- Technique: FIRST_VALUE() to index each listing, then averaging across listings in a category.
WITH indexed AS (
    SELECT category, model, source, date,
           100.0 * price / FIRST_VALUE(price) OVER (PARTITION BY model, source ORDER BY date) AS idx
    FROM v_daily
)
SELECT category, date, ROUND(AVG(idx), 2) AS price_index, COUNT(*) AS listings
FROM indexed
GROUP BY category, date
ORDER BY category, date;
