-- Convenience views over the star schema. Created by analytics/warehouse.py.

-- Daily prices with readable labels; only days that actually have a reading.
CREATE VIEW v_daily AS
SELECT d.date, p.category, p.model, s.source, d.price, d.day_low, d.mrp,
       d.rating, d.review_count, d.readings
FROM fact_daily_price d
JOIN dim_product p USING (product_id)
JOIN dim_source  s USING (source_id)
WHERE d.observed = 1;

-- Amazon vs Flipkart on the same product and day.
CREATE VIEW v_price_gap AS
SELECT a.date, a.category, a.model,
       a.price AS amazon_price, f.price AS flipkart_price,
       a.price - f.price AS gap,
       ROUND(100.0 * (a.price - f.price) / f.price, 2) AS gap_pct
FROM v_daily a
JOIN v_daily f ON f.model = a.model AND f.date = a.date AND f.source = 'Flipkart'
WHERE a.source = 'Amazon';
