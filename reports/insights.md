# Pricing insights

Built from **1 day(s)** of real prices scraped from Amazon.in and Flipkart (5 listings). Regenerated daily by the analytics workflow.

> Trend findings unlock at 7 days of data (14% there). Snapshot findings below.

## Key findings

**1. Deepest discount: AirPods Pro 2 on Flipkart at 16% below MRP (₹19,990 vs ₹23,900). 1 listing(s) sell at full MRP.**  
Evidence: Latest observed day, listings where the retailer shows an MRP.  
Recommendation: Use discount depth, not list price, when comparing promotional intensity between categories.

**2. Offers (bank/exchange-linked 'Buy at' prices) cut a further 4.7% on average across 5 listings, up to 5.0%.**  
Evidence: Difference between the listed price and the 'Buy at' price on each product page.  
Recommendation: Track the offer price as its own series: retailers compete on offers while keeping list prices fixed.

**3. 2 tracked listing(s) are marked out of stock on the latest day: MacBook Air M4 (Flipkart), iPhone 16 (Flipkart).**  
Evidence: schema.org availability on the product page.  
Recommendation: Exclude out-of-stock days from price comparisons; a price you cannot buy at is not competitive pressure.

**4. No cross-retailer comparison yet: Amazon has not returned a price on a day Flipkart did.**  
Evidence: Amazon shows a bot challenge to cloud collectors (see the data-quality report).  
Recommendation: Run scripts/collect_local.ps1 from a home connection to add Amazon readings.

## Latest prices

| category   | model          | source   |   price |   mrp |   offer_price |   discount_pct |   rating | in_stock   |
|:-----------|:---------------|:---------|--------:|------:|--------------:|---------------:|---------:|:-----------|
| Earbuds    | AirPods Pro 2  | Flipkart |   19990 | 23900 |         18990 |           16.4 |      4.6 | True       |
| Laptop     | MacBook Air M4 | Flipkart |   97900 | 97900 |         93900 |            0   |      4.7 | False      |
| Smartphone | iPhone 15      | Flipkart |   59900 |   nan |         56905 |          nan   |      4.6 | True       |
| Smartphone | iPhone 16      | Flipkart |   69900 |   nan |         66405 |          nan   |      4.6 | False      |
| Smartphone | iPhone 17      | Flipkart |   89100 | 99900 |         85100 |           10.8 |      4.6 | True       |

## Discount depth

![Discount depth](figures/discounts.png)

