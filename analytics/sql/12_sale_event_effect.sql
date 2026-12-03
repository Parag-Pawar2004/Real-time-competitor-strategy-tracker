-- Question: Are prices lower during known sale windows than outside them?
-- Business use: quantifies how much festive/marketplace sales actually move prices.
-- Technique: join to the date dimension, grouped comparison.
SELECT d.model, d.source,
       ROUND(AVG(CASE WHEN dd.is_sale = 1 THEN d.price END), 0) AS avg_price_sale,
       ROUND(AVG(CASE WHEN dd.is_sale = 0 THEN d.price END), 0) AS avg_price_normal,
       SUM(dd.is_sale) AS sale_days, SUM(1 - dd.is_sale) AS normal_days,
       ROUND(100.0 * (AVG(CASE WHEN dd.is_sale = 1 THEN d.price END)
                    - AVG(CASE WHEN dd.is_sale = 0 THEN d.price END))
             / AVG(CASE WHEN dd.is_sale = 0 THEN d.price END), 2) AS sale_effect_pct
FROM v_daily d
JOIN dim_date dd ON dd.date = d.date
GROUP BY d.model, d.source
ORDER BY sale_effect_pct;
