# SQL analysis on the scraped dataset

Each query answers one business question against the star-schema warehouse (`analytics/warehouse.py`) built from the real scraped data in `data/real/`. Results below are regenerated daily by the analytics workflow; full outputs are in `bi/exports/sql/`. A query with 0 rows needs more history (for example, a day-over-day change needs at least two days).

| # | Question | Technique | Rows |
|---|---|---|---|
| [01](#01_latest_price_per_listing) | What is the most recent price of every tracked listing, and when was it seen? | ROW_NUMBER() window to pick the newest reading per partition. | 9 |
| [02](#02_cheapest_retailer_today) | For each product on the latest day both retailers were observed, which one is cheaper and by how much? | CTE + MAX(date) per product + CASE. | 3 |
| [03](#03_price_gap_trend) | How has the Amazon-minus-Flipkart price gap moved day by day for each product? | self-join of the daily fact on product and date (via v_price_gap). | 14 |
| [04](#04_share_of_days_cheaper) | On what share of days was each retailer the cheaper one, per product? | conditional aggregation (SUM over CASE). | 3 |
| [05](#05_daily_price_change) | How much did each listing's price change from its previous observed day? | LAG() over each listing's ordered history. | 161 |
| [06](#06_price_change_frequency) | How often does each retailer reprice each product? | LAG() in a CTE, then aggregation of the change flags. | 9 |
| [07](#07_rolling_7day_average) | What is each listing's 7-day rolling average price, and how far is today's price from it? | AVG() with a ROWS frame (6 PRECEDING to CURRENT ROW). | 161 |
| [08](#08_price_volatility) | Which listings have the most volatile prices? | standard deviation from E[x^2] - E[x]^2 (SQLite has no STDEV), coefficient of variation. | 7 |
| [09](#09_discount_depth) | How deep is the current discount from MRP on each listing, where MRP is shown? | filtering NULLs, ratio arithmetic, latest-row selection. | 7 |
| [10](#10_lowest_price_and_when) | What is the lowest price ever seen for each listing, when, and how far is the current price above it? | two ranked CTEs (lowest, newest) joined back together. | 9 |
| [11](#11_price_drop_events) | When did a listing's price fall at least 5% below its highest price of the previous 7 days? | MAX() over a frame that excludes the current row. | 4 |
| [12](#12_sale_event_effect) | Are prices lower during known sale windows than outside them? | join to the date dimension, grouped comparison. | 9 |
| [13](#13_weekday_pattern) | Do prices differ by day of week? | each day's price indexed to its listing's mean, then averaged by weekday. | 7 |
| [14](#14_category_price_index) | How have prices moved per category since tracking began (first day = 100)? | FIRST_VALUE() to index each listing, then averaging across listings in a category. | 78 |
| [15](#15_collection_success_by_retailer) | How reliable is collection per retailer, and what goes wrong when it fails? | grouped percentages plus a correlated breakdown by status. | 8 |
| [16](#16_failure_streaks) | What are the longest runs of consecutive failed fetches per listing? | gaps-and-islands (difference of two ROW_NUMBER sequences). | 20 |
| [17](#17_review_rating_distribution) | How are review star ratings distributed per product, and what share is 4 stars or above? | conditional aggregation across rating buckets. | 6 |
| [18](#18_review_velocity_vs_price) | Do listings gain ratings faster on days their price is lower? | LAG() on two measures, then bucketed comparison. | 11 |

<a id="01_latest_price_per_listing"></a>
## 01. What is the most recent price of every tracked listing, and when was it seen?

*Why it matters:* the "current prices" table at the top of any pricing dashboard.  
*Technique:* ROW_NUMBER() window to pick the newest reading per partition.

<details><summary>SQL</summary>

```sql
-- Question: What is the most recent price of every tracked listing, and when was it seen?
-- Business use: the "current prices" table at the top of any pricing dashboard.
-- Technique: ROW_NUMBER() window to pick the newest reading per partition.
WITH ranked AS (
    SELECT p.category, p.model, s.source, r.price, r.mrp, r.rating, r.observed_at,
           ROW_NUMBER() OVER (PARTITION BY r.product_id, r.source_id ORDER BY r.observed_at DESC) AS rn
    FROM fact_price_reading r
    JOIN dim_product p USING (product_id)
    JOIN dim_source  s USING (source_id)
)
SELECT category, model, source, price, mrp, rating, observed_at
FROM ranked
WHERE rn = 1
ORDER BY category, model, source;
```

</details>

| category   | model          | source   |   price |   mrp |   rating | observed_at              |
|:-----------|:---------------|:---------|--------:|------:|---------:|:-------------------------|
| Earbuds    | AirPods Pro 2  | Flipkart |   19990 | 23900 |      4.6 | 2027-01-02T12:04:26+0530 |
| Laptop     | MacBook Air M4 | Flipkart |   97900 | 97900 |      4.7 | 2027-01-02T12:04:19+0530 |
| Smartphone | Galaxy S25     | Flipkart |   80999 |   nan |      4.6 | 2027-01-02T12:04:12+0530 |
| Smartphone | iPhone 15      | Amazon   |   63990 | 69900 |      4.5 | 2026-12-31T01:08:35+0530 |
| Smartphone | iPhone 15      | Flipkart |   59900 |   nan |      4.6 | 2027-01-02T12:03:49+0530 |
| Smartphone | iPhone 16      | Amazon   |   71999 | 89900 |      4.5 | 2026-12-31T01:08:43+0530 |
| Smartphone | iPhone 16      | Flipkart |   69900 |   nan |      4.6 | 2027-01-02T12:03:57+0530 |
| Smartphone | iPhone 17      | Amazon   |   94900 | 99900 |      4.7 | 2026-12-05T13:26:13+0530 |
| Smartphone | iPhone 17      | Flipkart |   89100 | 99900 |      4.6 | 2027-01-02T12:04:06+0530 |

<a id="02_cheapest_retailer_today"></a>
## 02. For each product on the latest day both retailers were observed, which one is cheaper and by how much?

*Why it matters:* where should a buyer (or our own pricing) look right now?  
*Technique:* CTE + MAX(date) per product + CASE.

<details><summary>SQL</summary>

```sql
-- Question: For each product on the latest day both retailers were observed, which one is cheaper and by how much?
-- Business use: where should a buyer (or our own pricing) look right now?
-- Technique: CTE + MAX(date) per product + CASE.
WITH latest AS (
    SELECT model, MAX(date) AS date FROM v_price_gap GROUP BY model
)
SELECT g.category, g.model, g.date, g.amazon_price, g.flipkart_price,
       CASE WHEN g.gap > 0 THEN 'Flipkart' WHEN g.gap < 0 THEN 'Amazon' ELSE 'Tie' END AS cheaper,
       ABS(g.gap) AS saving, ABS(g.gap_pct) AS saving_pct
FROM v_price_gap g
JOIN latest l USING (model, date)
ORDER BY saving_pct DESC;
```

</details>

| category   | model     | date       |   amazon_price |   flipkart_price | cheaper   |   saving |   saving_pct |
|:-----------|:----------|:-----------|---------------:|-----------------:|:----------|---------:|-------------:|
| Smartphone | iPhone 15 | 2026-12-31 |          63990 |            59900 | Flipkart  |     4090 |         6.83 |
| Smartphone | iPhone 17 | 2026-12-05 |          94900 |            91200 | Flipkart  |     3700 |         4.06 |
| Smartphone | iPhone 16 | 2026-12-31 |          71999 |            69900 | Flipkart  |     2099 |         3    |

<a id="03_price_gap_trend"></a>
## 03. How has the Amazon-minus-Flipkart price gap moved day by day for each product?

*Why it matters:* is one retailer consistently undercutting the other, or does the lead switch?  
*Technique:* self-join of the daily fact on product and date (via v_price_gap).

<details><summary>SQL</summary>

```sql
-- Question: How has the Amazon-minus-Flipkart price gap moved day by day for each product?
-- Business use: is one retailer consistently undercutting the other, or does the lead switch?
-- Technique: self-join of the daily fact on product and date (via v_price_gap).
SELECT model, date, amazon_price, flipkart_price, gap, gap_pct
FROM v_price_gap
ORDER BY model, date;
```

</details>

| model     | date       |   amazon_price |   flipkart_price |   gap |   gap_pct |
|:----------|:-----------|---------------:|-----------------:|------:|----------:|
| iPhone 15 | 2026-12-31 |          63990 |            59900 |  4090 |      6.83 |
| iPhone 16 | 2026-12-05 |          76990 |            69900 |  7090 |     10.14 |
| iPhone 16 | 2026-12-11 |          76990 |            69900 |  7090 |     10.14 |
| iPhone 16 | 2026-12-17 |          75900 |            69900 |  6000 |      8.58 |
| iPhone 16 | 2026-12-19 |          75900 |            69900 |  6000 |      8.58 |
| iPhone 16 | 2026-12-20 |          75900 |            69900 |  6000 |      8.58 |
| iPhone 16 | 2026-12-21 |          75900 |            69900 |  6000 |      8.58 |
| iPhone 16 | 2026-12-23 |          75900 |            69900 |  6000 |      8.58 |
| iPhone 16 | 2026-12-24 |          75900 |            69900 |  6000 |      8.58 |
| iPhone 16 | 2026-12-26 |          71999 |            69900 |  2099 |      3    |

_Showing 10 of 14 rows._

<a id="04_share_of_days_cheaper"></a>
## 04. On what share of days was each retailer the cheaper one, per product?

*Why it matters:* a single "who usually wins on price" number per product.  
*Technique:* conditional aggregation (SUM over CASE).

<details><summary>SQL</summary>

```sql
-- Question: On what share of days was each retailer the cheaper one, per product?
-- Business use: a single "who usually wins on price" number per product.
-- Technique: conditional aggregation (SUM over CASE).
SELECT model,
       COUNT(*) AS days_compared,
       ROUND(100.0 * SUM(CASE WHEN gap < 0 THEN 1 ELSE 0 END) / COUNT(*), 1) AS pct_amazon_cheaper,
       ROUND(100.0 * SUM(CASE WHEN gap > 0 THEN 1 ELSE 0 END) / COUNT(*), 1) AS pct_flipkart_cheaper,
       ROUND(100.0 * SUM(CASE WHEN gap = 0 THEN 1 ELSE 0 END) / COUNT(*), 1) AS pct_equal,
       ROUND(AVG(gap_pct), 2) AS avg_gap_pct
FROM v_price_gap
GROUP BY model
ORDER BY days_compared DESC;
```

</details>

| model     |   days_compared |   pct_amazon_cheaper |   pct_flipkart_cheaper |   pct_equal |   avg_gap_pct |
|:----------|----------------:|---------------------:|-----------------------:|------------:|--------------:|
| iPhone 16 |              12 |                    0 |                    100 |           0 |          6.98 |
| iPhone 17 |               1 |                    0 |                    100 |           0 |          4.06 |
| iPhone 15 |               1 |                    0 |                    100 |           0 |          6.83 |

<a id="05_daily_price_change"></a>
## 05. How much did each listing's price change from its previous observed day?

*Why it matters:* the raw feed for price-change alerts.  
*Technique:* LAG() over each listing's ordered history.

<details><summary>SQL</summary>

```sql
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
```

</details>

| category   | model         | source   | date       |   price |   previous_price |   change |   change_pct |
|:-----------|:--------------|:---------|:-----------|--------:|-----------------:|---------:|-------------:|
| Earbuds    | AirPods Pro 2 | Flipkart | 2026-12-03 |   19990 |              nan |      nan |          nan |
| Earbuds    | AirPods Pro 2 | Flipkart | 2026-12-05 |   19990 |            19990 |        0 |            0 |
| Earbuds    | AirPods Pro 2 | Flipkart | 2026-12-06 |   19990 |            19990 |        0 |            0 |
| Earbuds    | AirPods Pro 2 | Flipkart | 2026-12-08 |   19990 |            19990 |        0 |            0 |
| Earbuds    | AirPods Pro 2 | Flipkart | 2026-12-09 |   19990 |            19990 |        0 |            0 |
| Earbuds    | AirPods Pro 2 | Flipkart | 2026-12-10 |   19990 |            19990 |        0 |            0 |
| Earbuds    | AirPods Pro 2 | Flipkart | 2026-12-11 |   19990 |            19990 |        0 |            0 |
| Earbuds    | AirPods Pro 2 | Flipkart | 2026-12-14 |   19990 |            19990 |        0 |            0 |
| Earbuds    | AirPods Pro 2 | Flipkart | 2026-12-16 |   19990 |            19990 |        0 |            0 |
| Earbuds    | AirPods Pro 2 | Flipkart | 2026-12-17 |   19990 |            19990 |        0 |            0 |

_Showing 10 of 161 rows._

<a id="06_price_change_frequency"></a>
## 06. How often does each retailer reprice each product?

*Why it matters:* separates actively managed listings from "set and forget" ones.  
*Technique:* LAG() in a CTE, then aggregation of the change flags.

<details><summary>SQL</summary>

```sql
-- Question: How often does each retailer reprice each product?
-- Business use: separates actively managed listings from "set and forget" ones.
-- Technique: LAG() in a CTE, then aggregation of the change flags.
WITH moves AS (
    SELECT model, source, date, price,
           CASE WHEN price <> LAG(price) OVER (PARTITION BY model, source ORDER BY date) THEN 1 ELSE 0 END AS changed
    FROM v_daily
)
SELECT model, source,
       COUNT(*) AS days_observed,
       SUM(changed) AS price_changes,
       ROUND(1.0 * SUM(changed) / NULLIF(COUNT(*) - 1, 0), 3) AS changes_per_day,
       ROUND(1.0 * (COUNT(*) - 1) / NULLIF(SUM(changed), 0), 1) AS avg_days_between_changes
FROM moves
GROUP BY model, source
ORDER BY changes_per_day DESC;
```

</details>

| model          | source   |   days_observed |   price_changes |   changes_per_day |   avg_days_between_changes |
|:---------------|:---------|----------------:|----------------:|------------------:|---------------------------:|
| iPhone 16      | Amazon   |              12 |               2 |             0.182 |                        5.5 |
| iPhone 17      | Flipkart |              26 |               3 |             0.12  |                        8.3 |
| Galaxy S25     | Flipkart |              17 |               1 |             0.063 |                       16   |
| AirPods Pro 2  | Flipkart |              26 |               0 |             0     |                      nan   |
| MacBook Air M4 | Flipkart |              26 |               0 |             0     |                      nan   |
| iPhone 15      | Flipkart |              26 |               0 |             0     |                      nan   |
| iPhone 16      | Flipkart |              26 |               0 |             0     |                      nan   |
| iPhone 15      | Amazon   |               1 |               0 |           nan     |                      nan   |
| iPhone 17      | Amazon   |               1 |               0 |           nan     |                      nan   |

<a id="07_rolling_7day_average"></a>
## 07. What is each listing's 7-day rolling average price, and how far is today's price from it?

*Why it matters:* smooths noise; a price well below its rolling average is a deal.  
*Technique:* AVG() with a ROWS frame (6 PRECEDING to CURRENT ROW).

<details><summary>SQL</summary>

```sql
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
```

</details>

| model         | source   | date       |   price |   rolling_7d_avg |   days_in_window |   pct_vs_rolling |
|:--------------|:---------|:-----------|--------:|-----------------:|-----------------:|-----------------:|
| AirPods Pro 2 | Flipkart | 2026-12-03 |   19990 |            19990 |                1 |                0 |
| AirPods Pro 2 | Flipkart | 2026-12-05 |   19990 |            19990 |                2 |                0 |
| AirPods Pro 2 | Flipkart | 2026-12-06 |   19990 |            19990 |                3 |                0 |
| AirPods Pro 2 | Flipkart | 2026-12-08 |   19990 |            19990 |                4 |                0 |
| AirPods Pro 2 | Flipkart | 2026-12-09 |   19990 |            19990 |                5 |                0 |
| AirPods Pro 2 | Flipkart | 2026-12-10 |   19990 |            19990 |                6 |                0 |
| AirPods Pro 2 | Flipkart | 2026-12-11 |   19990 |            19990 |                7 |                0 |
| AirPods Pro 2 | Flipkart | 2026-12-14 |   19990 |            19990 |                7 |                0 |
| AirPods Pro 2 | Flipkart | 2026-12-16 |   19990 |            19990 |                7 |                0 |
| AirPods Pro 2 | Flipkart | 2026-12-17 |   19990 |            19990 |                7 |                0 |

_Showing 10 of 161 rows._

<a id="08_price_volatility"></a>
## 08. Which listings have the most volatile prices?

*Why it matters:* volatile listings need tighter monitoring and wider forecast intervals.  
*Technique:* standard deviation from E[x^2] - E[x]^2 (SQLite has no STDEV), coefficient of variation.

<details><summary>SQL</summary>

```sql
-- Question: Which listings have the most volatile prices?
-- Business use: volatile listings need tighter monitoring and wider forecast intervals.
-- Technique: standard deviation from E[x^2] - E[x]^2 (SQLite has no STDEV), coefficient of variation.
SELECT model, source,
       COUNT(*) AS days,
       ROUND(AVG(price), 0) AS mean_price,
       MIN(price) AS min_price, MAX(price) AS max_price,
       ROUND(SQRT(MAX(AVG(price * price) - AVG(price) * AVG(price), 0)), 0) AS std_price,
       ROUND(100.0 * SQRT(MAX(AVG(price * price) - AVG(price) * AVG(price), 0)) / AVG(price), 2) AS cv_pct
FROM v_daily
GROUP BY model, source
HAVING COUNT(*) >= 2
ORDER BY cv_pct DESC;
```

</details>

| model          | source   |   days |   mean_price |   min_price |   max_price |   std_price |   cv_pct |
|:---------------|:---------|-------:|-------------:|------------:|------------:|------------:|---------:|
| iPhone 16      | Amazon   |     12 |        74781 |       71999 |       76990 |        2005 |     2.68 |
| iPhone 17      | Flipkart |     26 |        89723 |       89100 |       93100 |        1341 |     1.49 |
| Galaxy S25     | Flipkart |     17 |        80117 |       79999 |       80999 |         322 |     0.4  |
| AirPods Pro 2  | Flipkart |     26 |        19990 |       19990 |       19990 |           0 |     0    |
| MacBook Air M4 | Flipkart |     26 |        97900 |       97900 |       97900 |           0 |     0    |
| iPhone 15      | Flipkart |     26 |        59900 |       59900 |       59900 |           0 |     0    |
| iPhone 16      | Flipkart |     26 |        69900 |       69900 |       69900 |           0 |     0    |

<a id="09_discount_depth"></a>
## 09. How deep is the current discount from MRP on each listing, where MRP is shown?

*Why it matters:* discount depth is the lever retailers advertise; compares promotional intensity.  
*Technique:* filtering NULLs, ratio arithmetic, latest-row selection.

<details><summary>SQL</summary>

```sql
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
```

</details>

| category   | model          | source   | date       |   mrp |   price |   discount_pct |
|:-----------|:---------------|:---------|:-----------|------:|--------:|---------------:|
| Smartphone | iPhone 16      | Amazon   | 2026-12-31 | 89900 |   71999 |           19.9 |
| Earbuds    | AirPods Pro 2  | Flipkart | 2027-01-02 | 23900 |   19990 |           16.4 |
| Smartphone | iPhone 17      | Flipkart | 2027-01-02 | 99900 |   89100 |           10.8 |
| Smartphone | iPhone 15      | Amazon   | 2026-12-31 | 69900 |   63990 |            8.5 |
| Smartphone | iPhone 17      | Amazon   | 2026-12-05 | 99900 |   94900 |            5   |
| Smartphone | Galaxy S25     | Flipkart | 2026-12-31 | 80999 |   79999 |            1.2 |
| Laptop     | MacBook Air M4 | Flipkart | 2027-01-02 | 97900 |   97900 |            0   |

<a id="10_lowest_price_and_when"></a>
## 10. What is the lowest price ever seen for each listing, when, and how far is the current price above it?

*Why it matters:* "is now a good time to buy?" and how much headroom a price cut has.  
*Technique:* two ranked CTEs (lowest, newest) joined back together.

<details><summary>SQL</summary>

```sql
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
```

</details>

| model          | source   |   lowest_price | lowest_on   |   current_price |   pct_above_lowest |
|:---------------|:---------|---------------:|:------------|----------------:|-------------------:|
| Galaxy S25     | Flipkart |          79999 | 2026-12-17  |           80999 |               1.25 |
| AirPods Pro 2  | Flipkart |          19990 | 2026-12-03  |           19990 |               0    |
| MacBook Air M4 | Flipkart |          97900 | 2026-12-03  |           97900 |               0    |
| iPhone 15      | Amazon   |          63990 | 2026-12-31  |           63990 |               0    |
| iPhone 15      | Flipkart |          59900 | 2026-12-03  |           59900 |               0    |
| iPhone 16      | Amazon   |          71999 | 2026-12-26  |           71999 |               0    |
| iPhone 16      | Flipkart |          69900 | 2026-12-03  |           69900 |               0    |
| iPhone 17      | Amazon   |          94900 | 2026-12-05  |           94900 |               0    |
| iPhone 17      | Flipkart |          89100 | 2026-12-03  |           89100 |               0    |

<a id="11_price_drop_events"></a>
## 11. When did a listing's price fall at least 5% below its highest price of the previous 7 days?

*Why it matters:* detects flash sales and competitor price cuts; also the label for the event model.  
*Technique:* MAX() over a frame that excludes the current row.

<details><summary>SQL</summary>

```sql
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
```

</details>

| model     | source   | date       |   prior_7d_high |   price |   drop_pct |
|:----------|:---------|:-----------|----------------:|--------:|-----------:|
| iPhone 16 | Amazon   | 2026-12-26 |           76990 |   71999 |      -6.48 |
| iPhone 16 | Amazon   | 2026-12-27 |           75900 |   71999 |      -5.14 |
| iPhone 16 | Amazon   | 2026-12-28 |           75900 |   71999 |      -5.14 |
| iPhone 16 | Amazon   | 2026-12-31 |           75900 |   71999 |      -5.14 |

<a id="12_sale_event_effect"></a>
## 12. Are prices lower during known sale windows than outside them?

*Why it matters:* quantifies how much festive/marketplace sales actually move prices.  
*Technique:* join to the date dimension, grouped comparison.

<details><summary>SQL</summary>

```sql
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
```

</details>

| model          | source   |   avg_price_sale |   avg_price_normal |   sale_days |   normal_days |   sale_effect_pct |
|:---------------|:---------|-----------------:|-------------------:|------------:|--------------:|------------------:|
| iPhone 15      | Amazon   |            63990 |                nan |           1 |             0 |            nan    |
| iPhone 17      | Amazon   |              nan |              94900 |           0 |             1 |            nan    |
| iPhone 16      | Amazon   |            73950 |              76445 |           8 |             4 |             -3.26 |
| iPhone 17      | Flipkart |            89100 |              90257 |          12 |            14 |             -1.28 |
| Galaxy S25     | Flipkart |            79999 |              80399 |          12 |             5 |             -0.5  |
| AirPods Pro 2  | Flipkart |            19990 |              19990 |          12 |            14 |              0    |
| MacBook Air M4 | Flipkart |            97900 |              97900 |          12 |            14 |              0    |
| iPhone 15      | Flipkart |            59900 |              59900 |          12 |            14 |              0    |
| iPhone 16      | Flipkart |            69900 |              69900 |          12 |            14 |              0    |

<a id="13_weekday_pattern"></a>
## 13. Do prices differ by day of week?

*Why it matters:* tests the folk belief that prices drop on weekends.  
*Technique:* each day's price indexed to its listing's mean, then averaged by weekday.

<details><summary>SQL</summary>

```sql
-- Question: Do prices differ by day of week?
-- Business use: tests the folk belief that prices drop on weekends.
-- Technique: each day's price indexed to its listing's mean, then averaged by weekday.
WITH indexed AS (
    SELECT d.model, d.source, dd.day_of_week, dd.day_name,
           100.0 * d.price / AVG(d.price) OVER (PARTITION BY d.model, d.source) AS price_index
    FROM v_daily d JOIN dim_date dd ON dd.date = d.date
)
SELECT day_of_week, day_name, COUNT(*) AS observations, ROUND(AVG(price_index), 2) AS avg_price_index
FROM indexed
GROUP BY day_of_week, day_name
ORDER BY day_of_week;
```

</details>

|   day_of_week | day_name   |   observations |   avg_price_index |
|--------------:|:-----------|---------------:|------------------:|
|             0 | Mon        |             19 |             99.76 |
|             1 | Tue        |             17 |            100.12 |
|             2 | Wed        |             23 |            100.13 |
|             3 | Thu        |             32 |             99.99 |
|             4 | Fri        |             24 |            100.04 |
|             5 | Sat        |             27 |            100.04 |
|             6 | Sun        |             19 |             99.88 |

<a id="14_category_price_index"></a>
## 14. How have prices moved per category since tracking began (first day = 100)?

*Why it matters:* one comparable line per category for an executive summary.  
*Technique:* FIRST_VALUE() to index each listing, then averaging across listings in a category.

<details><summary>SQL</summary>

```sql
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
```

</details>

| category   | date       |   price_index |   listings |
|:-----------|:-----------|--------------:|-----------:|
| Earbuds    | 2026-12-03 |           100 |          1 |
| Earbuds    | 2026-12-05 |           100 |          1 |
| Earbuds    | 2026-12-06 |           100 |          1 |
| Earbuds    | 2026-12-08 |           100 |          1 |
| Earbuds    | 2026-12-09 |           100 |          1 |
| Earbuds    | 2026-12-10 |           100 |          1 |
| Earbuds    | 2026-12-11 |           100 |          1 |
| Earbuds    | 2026-12-14 |           100 |          1 |
| Earbuds    | 2026-12-16 |           100 |          1 |
| Earbuds    | 2026-12-17 |           100 |          1 |

_Showing 10 of 78 rows._

<a id="15_collection_success_by_retailer"></a>
## 15. How reliable is collection per retailer, and what goes wrong when it fails?

*Why it matters:* data-quality KPI; a pricing dashboard is only as good as its feed.  
*Technique:* grouped percentages plus a correlated breakdown by status.

<details><summary>SQL</summary>

```sql
-- Question: How reliable is collection per retailer, and what goes wrong when it fails?
-- Business use: data-quality KPI; a pricing dashboard is only as good as its feed.
-- Technique: grouped percentages plus a correlated breakdown by status.
SELECT s.source, a.status, COUNT(*) AS attempts,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (PARTITION BY s.source), 1) AS pct_of_retailer
FROM fact_collection_attempt a
JOIN dim_source s USING (source_id)
GROUP BY s.source, a.status
ORDER BY s.source, attempts DESC;
```

</details>

| source   | status     |   attempts |   pct_of_retailer |
|:---------|:-----------|-----------:|------------------:|
| Amazon   | throttled  |        157 |              58.6 |
| Amazon   | rejected   |         48 |              17.9 |
| Amazon   | blocked    |         43 |              16   |
| Amazon   | ok         |         20 |               7.5 |
| Flipkart | ok         |        303 |              75.4 |
| Flipkart | throttled  |         84 |              20.9 |
| Flipkart | site_error |         12 |               3   |
| Flipkart | rejected   |          3 |               0.7 |

<a id="16_failure_streaks"></a>
## 16. What are the longest runs of consecutive failed fetches per listing?

*Why it matters:* separates a one-off block from a broken selector or dead URL.  
*Technique:* gaps-and-islands (difference of two ROW_NUMBER sequences).

<details><summary>SQL</summary>

```sql
-- Question: What are the longest runs of consecutive failed fetches per listing?
-- Business use: separates a one-off block from a broken selector or dead URL.
-- Technique: gaps-and-islands (difference of two ROW_NUMBER sequences).
WITH ordered AS (
    SELECT p.model, s.source, a.started_at, a.status,
           ROW_NUMBER() OVER (PARTITION BY a.product_id, a.source_id ORDER BY a.started_at)
         - ROW_NUMBER() OVER (PARTITION BY a.product_id, a.source_id, (a.status = 'ok') ORDER BY a.started_at) AS island
    FROM fact_collection_attempt a
    JOIN dim_product p USING (product_id)
    JOIN dim_source  s USING (source_id)
)
SELECT model, source, COUNT(*) AS consecutive_failures,
       MIN(started_at) AS from_run, MAX(started_at) AS to_run,
       GROUP_CONCAT(DISTINCT status) AS statuses
FROM ordered
WHERE status <> 'ok'
GROUP BY model, source, island
ORDER BY consecutive_failures DESC
LIMIT 20;
```

</details>

| model          | source   |   consecutive_failures | from_run                 | to_run                   | statuses                      |
|:---------------|:---------|-----------------------:|:-------------------------|:-------------------------|:------------------------------|
| MacBook Air M4 | Amazon   |                     67 | 2026-12-03T18:37:20+0530 | 2027-01-02T12:03:47+0530 | throttled,rejected            |
| iPhone 15      | Amazon   |                     61 | 2026-12-03T18:37:20+0530 | 2026-12-30T12:09:34+0530 | blocked,throttled,rejected    |
| iPhone 17      | Amazon   |                     60 | 2026-12-06T02:06:15+0530 | 2027-01-02T12:03:47+0530 | throttled,rejected            |
| Galaxy S25     | Flipkart |                     24 | 2026-12-03T18:37:20+0530 | 2026-12-17T02:39:18+0530 | rejected,site_error,throttled |
| iPhone 16      | Amazon   |                      8 | 2026-12-06T02:06:15+0530 | 2026-12-10T08:43:01+0530 | throttled                     |
| iPhone 16      | Amazon   |                      6 | 2026-12-12T15:11:50+0530 | 2026-12-16T14:09:25+0530 | throttled                     |
| iPhone 15      | Amazon   |                      5 | 2026-12-31T12:04:35+0530 | 2027-01-02T12:03:47+0530 | blocked                       |
| iPhone 16      | Amazon   |                      5 | 2026-12-03T18:37:20+0530 | 2026-12-04T13:29:28+0530 | throttled                     |
| iPhone 16      | Amazon   |                      5 | 2026-12-17T11:29:12+0530 | 2026-12-18T18:24:01+0530 | throttled                     |
| iPhone 16      | Amazon   |                      5 | 2026-12-24T19:34:42+0530 | 2026-12-26T04:29:59+0530 | throttled                     |

_Showing 10 of 20 rows._

<a id="17_review_rating_distribution"></a>
## 17. How are review star ratings distributed per product, and what share is 4 stars or above?

*Why it matters:* quick sentiment proxy before any NLP.  
*Technique:* conditional aggregation across rating buckets.

<details><summary>SQL</summary>

```sql
-- Question: How are review star ratings distributed per product, and what share is 4 stars or above?
-- Business use: quick sentiment proxy before any NLP.
-- Technique: conditional aggregation across rating buckets.
SELECT p.category, p.model, s.source, COUNT(*) AS reviews,
       ROUND(AVG(r.rating), 2) AS avg_rating,
       SUM(CASE WHEN r.rating >= 4 THEN 1 ELSE 0 END) AS positive,
       SUM(CASE WHEN r.rating <= 2 THEN 1 ELSE 0 END) AS negative,
       ROUND(100.0 * SUM(CASE WHEN r.rating >= 4 THEN 1 ELSE 0 END) / COUNT(*), 1) AS pct_4plus
FROM fact_review r
JOIN dim_product p USING (product_id)
JOIN dim_source  s USING (source_id)
GROUP BY p.category, p.model, s.source
ORDER BY reviews DESC;
```

</details>

| category   | model          | source   |   reviews |   avg_rating |   positive |   negative |   pct_4plus |
|:-----------|:---------------|:---------|----------:|-------------:|-----------:|-----------:|------------:|
| Smartphone | iPhone 17      | Flipkart |         7 |         5    |          7 |          0 |         100 |
| Smartphone | iPhone 15      | Flipkart |         6 |         4.83 |          6 |          0 |         100 |
| Smartphone | Galaxy S25     | Flipkart |         5 |         5    |          5 |          0 |         100 |
| Earbuds    | AirPods Pro 2  | Flipkart |         3 |         5    |          3 |          0 |         100 |
| Laptop     | MacBook Air M4 | Flipkart |         3 |         5    |          3 |          0 |         100 |
| Smartphone | iPhone 16      | Flipkart |         3 |         5    |          3 |          0 |         100 |

<a id="18_review_velocity_vs_price"></a>
## 18. Do listings gain ratings faster on days their price is lower?

*Why it matters:* rating-count growth is a public proxy for sales volume; this is the raw input to the elasticity model.  
*Technique:* LAG() on two measures, then bucketed comparison.

<details><summary>SQL</summary>

```sql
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
```

</details>

| model          | source   | price_move   |   days |   avg_new_ratings_per_day |
|:---------------|:---------|:-------------|-------:|--------------------------:|
| AirPods Pro 2  | Flipkart | unchanged    |     24 |                       0   |
| Galaxy S25     | Flipkart | price rose   |      1 |                       4   |
| Galaxy S25     | Flipkart | unchanged    |     15 |                       7.1 |
| MacBook Air M4 | Flipkart | unchanged    |     25 |                       0   |
| iPhone 15      | Flipkart | unchanged    |     23 |                       0.8 |
| iPhone 16      | Amazon   | price fell   |      2 |                      16   |
| iPhone 16      | Amazon   | unchanged    |      9 |                      17.4 |
| iPhone 16      | Flipkart | unchanged    |     21 |                       0.6 |
| iPhone 17      | Flipkart | price fell   |      1 |                       1   |
| iPhone 17      | Flipkart | price rose   |      2 |                      11.5 |

_Showing 10 of 11 rows._
