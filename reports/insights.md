# Pricing insights

Built from **25 day(s)** of real prices scraped from Amazon.in and Flipkart (9 listings). Regenerated daily by the analytics workflow.

## Key findings

**1. Deepest discount: iPhone 16 on Amazon at 20% below MRP (₹71,999 vs ₹89,900). 1 listing(s) sell at full MRP.**  
Evidence: Latest observed day, listings where the retailer shows an MRP.  
Recommendation: Use discount depth, not list price, when comparing promotional intensity between categories.

**2. Offers (bank/exchange-linked 'Buy at' prices) cut a further 4.8% on average across 6 listings, up to 5.0%.**  
Evidence: Difference between the listed price and the 'Buy at' price on each product page.  
Recommendation: Track the offer price as its own series: retailers compete on offers while keeping list prices fixed.

**3. 2 tracked listing(s) are marked out of stock on the latest day: MacBook Air M4 (Flipkart), iPhone 16 (Flipkart).**  
Evidence: schema.org availability on the product page.  
Recommendation: Exclude out-of-stock days from price comparisons; a price you cannot buy at is not competitive pressure.

**4. iPhone 15: Flipkart was cheaper by 6.8% on average over 1 day(s) with both prices.**  
Evidence: Days where both retailers returned a valid price.  
Recommendation: Match the cheaper retailer only where the gap exceeds the typical day-to-day move; smaller gaps are noise.

**5. iPhone 16: Flipkart was cheaper by 7.0% on average over 12 day(s) with both prices.**  
Evidence: Days where both retailers returned a valid price.  
Recommendation: Match the cheaper retailer only where the gap exceeds the typical day-to-day move; smaller gaps are noise.

**6. iPhone 17: Flipkart was cheaper by 4.1% on average over 1 day(s) with both prices.**  
Evidence: Days where both retailers returned a valid price.  
Recommendation: Match the cheaper retailer only where the gap exceeds the typical day-to-day move; smaller gaps are noise.

**7. Most actively repriced: iPhone 17 on Flipkart (3 changes in 25 days). 6 listing(s) did not change price at all.**  
Evidence: Day-over-day changes in the daily closing price.  
Recommendation: Monitor actively repriced listings more often; static ones can be checked daily.

## Latest prices

| category   | model          | source   |   price |   mrp |   offer_price |   discount_pct |   rating | in_stock   |
|:-----------|:---------------|:---------|--------:|------:|--------------:|---------------:|---------:|:-----------|
| Earbuds    | AirPods Pro 2  | Flipkart |   19990 | 23900 |         18990 |           16.4 |      4.6 | True       |
| Laptop     | MacBook Air M4 | Flipkart |   97900 | 97900 |         93900 |            0   |      4.7 | False      |
| Smartphone | Galaxy S25     | Flipkart |   80999 |   nan |         76999 |          nan   |      4.6 | True       |
| Smartphone | iPhone 15      | Amazon   |   63990 | 69900 |           nan |            8.5 |      4.5 |            |
| Smartphone | iPhone 15      | Flipkart |   59900 |   nan |         56905 |          nan   |      4.6 | True       |
| Smartphone | iPhone 16      | Amazon   |   71999 | 89900 |           nan |           19.9 |      4.5 | True       |
| Smartphone | iPhone 16      | Flipkart |   69900 |   nan |         66405 |          nan   |      4.6 | False      |
| Smartphone | iPhone 17      | Amazon   |   94900 | 99900 |           nan |            5   |      4.7 | True       |
| Smartphone | iPhone 17      | Flipkart |   89100 | 99900 |         85100 |           10.8 |      4.6 | True       |

## Price history

![Price history](figures/price_history.png)

## Discount depth

![Discount depth](figures/discounts.png)

## Cross-retailer gap

![Cross-retailer gap](figures/price_gap.png)

