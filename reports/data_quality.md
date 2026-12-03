# Data-quality scorecard

**Score: 78/100** · 2 collection runs since 2026-12-03 · 10 accepted readings · as of 2026-12-03T18:39 IST

| Check | Result | Detail |
|---|---|---|
| Collection success rate | ⚠️ warn | 50% of 20 page fetches produced an accepted price. |
| Blocking / throttling | ⚠️ warn | 40% of fetches were challenged, throttled or disallowed by robots.txt. |
| Validation rejections | ⚠️ warn | 2 readings rejected by price band, title or jump checks (kept out of the data). |
| Freshness | ⚠️ warn | 5 of 10 targets have no accepted reading in 24 h: Galaxy S25 (Flipkart), MacBook Air M4 (Amazon), iPhone 15 (Amazon), iPhone 16 (Amazon), iPhone 17 (Amazon) |
| Scraper drift | ✅ pass | No target is failing repeatedly. |
| Duplicate readings | ✅ pass | 0 duplicate (product, retailer, timestamp) rows. |
| Daily coverage | ✅ pass | 100% of series-days since each series started have at least one reading. |
| Parsing method | ✅ pass | 100% of prices came from structured data (stable); the rest from CSS selectors (fragile). |
| Price outliers | ✅ pass | 0 daily moves beyond 4 robust standard deviations (real sales or parsing slips; listed for review). |

## Reliability per listing

| model          | source   |   attempts |   stored |   success_rate |   failure_streak |   hours_since_ok | top_failure                                               |
|:---------------|:---------|-----------:|---------:|---------------:|-----------------:|-----------------:|:----------------------------------------------------------|
| AirPods Pro 2  | Flipkart |          2 |        2 |              1 |                0 |                0 |                                                           |
| Galaxy S25     | Flipkart |          2 |        0 |              0 |                2 |              nan | rejected: no price found by structured data or selectors  |
| MacBook Air M4 | Amazon   |          2 |        0 |              0 |                2 |              nan | throttled: host asked us to slow down earlier in this run |
| MacBook Air M4 | Flipkart |          2 |        2 |              1 |                0 |                0 |                                                           |
| iPhone 15      | Amazon   |          2 |        0 |              0 |                2 |              nan | blocked: bot challenge page; backing off until next run   |
| iPhone 15      | Flipkart |          2 |        2 |              1 |                0 |                0 |                                                           |
| iPhone 16      | Amazon   |          2 |        0 |              0 |                2 |              nan | throttled: host asked us to slow down earlier in this run |
| iPhone 16      | Flipkart |          2 |        2 |              1 |                0 |                0 |                                                           |
| iPhone 17      | Amazon   |          2 |        0 |              0 |                2 |              nan | throttled: host asked us to slow down earlier in this run |
| iPhone 17      | Flipkart |          2 |        2 |              1 |                0 |                0 |                                                           |

## Before and after: the original 2025 scraper vs now

| | 2025 team scraper | Current collector |
|---|---|---|
| Method | search results pages | fixed product pages, structured data first |
| Readings / attempts | 102 | 20 |
| Accepted as valid | 45% | 50% |

Why 2025 readings were rejected (same validation rules applied retroactively):

- rejected: no price parsed: 34
- rejected: placeholder 10,000 written on parse failure: 21
- rejected: outside plausible band 30,000-120,000: 1

The current collector's failures are mostly *blocks* (the retailer refusing automated access), which are recorded and retried, never stored as prices. The 2025 failures were *wrong values stored as data* (placeholders and other products' prices).
