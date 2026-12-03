-- Question: How has the Amazon-minus-Flipkart price gap moved day by day for each product?
-- Business use: is one retailer consistently undercutting the other, or does the lead switch?
-- Technique: self-join of the daily fact on product and date (via v_price_gap).
SELECT model, date, amazon_price, flipkart_price, gap, gap_pct
FROM v_price_gap
ORDER BY model, date;
