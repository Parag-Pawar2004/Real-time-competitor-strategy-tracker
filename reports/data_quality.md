# Data-quality scorecard

**Score: 61/100** · 39 collection runs since 2026-12-03 · 166 accepted readings · as of 2026-12-22T06:12 IST

| Check | Result | Detail |
|---|---|---|
| Collection success rate | ⚠️ warn | 43% of 390 page fetches produced an accepted price. |
| Blocking / throttling | ⚠️ warn | 46% of fetches were challenged, throttled or disallowed by robots.txt. |
| Validation rejections | ⚠️ warn | 34 readings rejected by price band, title or jump checks (kept out of the data). |
| Freshness | ⚠️ warn | 3 of 10 targets have no accepted reading in 24 h: MacBook Air M4 (Amazon), iPhone 15 (Amazon), iPhone 17 (Amazon) |
| Scraper drift | ⚠️ warn | 3 targets have failed 4+ runs in a row; selectors or URLs may need updating. |
| Duplicate readings | ✅ pass | 0 duplicate (product, retailer, timestamp) rows. |
| Daily coverage | ⚠️ warn | 76% of series-days since each series started have at least one reading. |
| Parsing method | ✅ pass | 92% of prices came from structured data (stable); the rest from CSS selectors (fragile). |
| Price outliers | ⚠️ warn | 1 daily moves beyond 4 robust standard deviations (real sales or parsing slips; listed for review). |

## Reliability per listing

| model          | source   |   attempts |   stored |   success_rate |   failure_streak |   hours_since_ok | top_failure                                                               |
|:---------------|:---------|-----------:|---------:|---------------:|-----------------:|-----------------:|:--------------------------------------------------------------------------|
| AirPods Pro 2  | Flipkart |         39 |       28 |          0.718 |                0 |              0   | throttled: host asked us to slow down earlier in this run                 |
| Galaxy S25     | Flipkart |         39 |       13 |          0.333 |                0 |              0   | site_error: retailer error page (e.g. Flipkart E002); will retry next run |
| MacBook Air M4 | Amazon   |         39 |        0 |          0     |               39 |            nan   | throttled: host asked us to slow down earlier in this run                 |
| MacBook Air M4 | Flipkart |         39 |       28 |          0.718 |                0 |              0   | throttled: host asked us to slow down earlier in this run                 |
| iPhone 15      | Amazon   |         39 |        0 |          0     |               39 |            nan   | blocked: bot challenge page; backing off until next run                   |
| iPhone 15      | Flipkart |         39 |       28 |          0.718 |                0 |              0   | throttled: HTTP 429; skipping host until next run                         |
| iPhone 16      | Amazon   |         39 |       11 |          0.282 |                2 |             18.9 | throttled: host asked us to slow down earlier in this run                 |
| iPhone 16      | Flipkart |         39 |       28 |          0.718 |                0 |              0   | throttled: host asked us to slow down earlier in this run                 |
| iPhone 17      | Amazon   |         39 |        2 |          0.051 |               32 |            400.8 | throttled: host asked us to slow down earlier in this run                 |
| iPhone 17      | Flipkart |         39 |       28 |          0.718 |                0 |              0   | throttled: host asked us to slow down earlier in this run                 |

## Before and after: the original 2025 scraper vs now

| | 2025 team scraper | Current collector |
|---|---|---|
| Method | search results pages | fixed product pages, structured data first |
| Readings / attempts | 102 | 390 |
| Accepted as valid | 45% | 43% |

Why 2025 readings were rejected (same validation rules applied retroactively):

- rejected: no price parsed: 34
- rejected: placeholder 10,000 written on parse failure: 21
- rejected: outside plausible band 30,000-120,000: 1

The current collector's failures are mostly *blocks* (the retailer refusing automated access), which are recorded and retried, never stored as prices. The 2025 failures were *wrong values stored as data* (placeholders and other products' prices).
