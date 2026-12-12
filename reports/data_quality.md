# Data-quality scorecard

**Score: 61/100** · 18 collection runs since 2026-12-03 · 71 accepted readings · as of 2026-12-12T15:11 IST

| Check | Result | Detail |
|---|---|---|
| Collection success rate | ❌ fail | 39% of 180 page fetches produced an accepted price. |
| Blocking / throttling | ⚠️ warn | 48% of fetches were challenged, throttled or disallowed by robots.txt. |
| Validation rejections | ⚠️ warn | 12 readings rejected by price band, title or jump checks (kept out of the data). |
| Freshness | ⚠️ warn | 9 of 10 targets have no accepted reading in 24 h: AirPods Pro 2 (Flipkart), Galaxy S25 (Flipkart), MacBook Air M4 (Amazon), MacBook Air M4 (Flipkart), iPhone 15 (Amazon), iPhone 15 (Flipkart), iPhone 16 (Flipkart), iPhone 17 (Amazon), iPhone 17 (Flipkart) |
| Scraper drift | ⚠️ warn | 4 targets have failed 4+ runs in a row; selectors or URLs may need updating. |
| Duplicate readings | ✅ pass | 0 duplicate (product, retailer, timestamp) rows. |
| Daily coverage | ⚠️ warn | 74% of series-days since each series started have at least one reading. |
| Parsing method | ✅ pass | 92% of prices came from structured data (stable); the rest from CSS selectors (fragile). |
| Price outliers | ✅ pass | 0 daily moves beyond 4 robust standard deviations (real sales or parsing slips; listed for review). |

## Reliability per listing

| model          | source   |   attempts |   stored |   success_rate |   failure_streak |   hours_since_ok | top_failure                                                               |
|:---------------|:---------|-----------:|---------:|---------------:|-----------------:|-----------------:|:--------------------------------------------------------------------------|
| AirPods Pro 2  | Flipkart |         18 |       13 |          0.722 |                2 |             34.8 | throttled: host asked us to slow down earlier in this run                 |
| Galaxy S25     | Flipkart |         18 |        0 |          0     |               18 |            nan   | site_error: retailer error page (e.g. Flipkart E002); will retry next run |
| MacBook Air M4 | Amazon   |         18 |        0 |          0     |               18 |            nan   | throttled: host asked us to slow down earlier in this run                 |
| MacBook Air M4 | Flipkart |         18 |       13 |          0.722 |                2 |             34.8 | throttled: host asked us to slow down earlier in this run                 |
| iPhone 15      | Amazon   |         18 |        0 |          0     |               18 |            nan   | blocked: bot challenge page; backing off until next run                   |
| iPhone 15      | Flipkart |         18 |       13 |          0.722 |                2 |             34.8 | throttled: HTTP 429; skipping host until next run                         |
| iPhone 16      | Amazon   |         18 |        4 |          0.222 |                1 |             18.4 | throttled: host asked us to slow down earlier in this run                 |
| iPhone 16      | Flipkart |         18 |       13 |          0.722 |                2 |             34.8 | throttled: host asked us to slow down earlier in this run                 |
| iPhone 17      | Amazon   |         18 |        2 |          0.111 |               11 |            169.8 | throttled: host asked us to slow down earlier in this run                 |
| iPhone 17      | Flipkart |         18 |       13 |          0.722 |                2 |             34.8 | throttled: host asked us to slow down earlier in this run                 |

## Before and after: the original 2025 scraper vs now

| | 2025 team scraper | Current collector |
|---|---|---|
| Method | search results pages | fixed product pages, structured data first |
| Readings / attempts | 102 | 180 |
| Accepted as valid | 45% | 39% |

Why 2025 readings were rejected (same validation rules applied retroactively):

- rejected: no price parsed: 34
- rejected: placeholder 10,000 written on parse failure: 21
- rejected: outside plausible band 30,000-120,000: 1

The current collector's failures are mostly *blocks* (the retailer refusing automated access), which are recorded and retried, never stored as prices. The 2025 failures were *wrong values stored as data* (placeholders and other products' prices).
