# Data-quality scorecard

**Score: 61/100** · 63 collection runs since 2026-12-03 · 299 accepted readings · as of 2026-12-31T12:04 IST

| Check | Result | Detail |
|---|---|---|
| Collection success rate | ⚠️ warn | 47% of 630 page fetches produced an accepted price. |
| Blocking / throttling | ⚠️ warn | 43% of fetches were challenged, throttled or disallowed by robots.txt. |
| Validation rejections | ⚠️ warn | 51 readings rejected by price band, title or jump checks (kept out of the data). |
| Freshness | ⚠️ warn | 2 of 10 targets have no accepted reading in 24 h: MacBook Air M4 (Amazon), iPhone 17 (Amazon) |
| Scraper drift | ⚠️ warn | 2 targets have failed 4+ runs in a row; selectors or URLs may need updating. |
| Duplicate readings | ✅ pass | 0 duplicate (product, retailer, timestamp) rows. |
| Daily coverage | ⚠️ warn | 84% of series-days since each series started have at least one reading. |
| Parsing method | ✅ pass | 93% of prices came from structured data (stable); the rest from CSS selectors (fragile). |
| Price outliers | ⚠️ warn | 3 daily moves beyond 4 robust standard deviations (real sales or parsing slips; listed for review). |

## Reliability per listing

| model          | source   |   attempts |   stored |   success_rate |   failure_streak |   hours_since_ok | top_failure                                               |
|:---------------|:---------|-----------:|---------:|---------------:|-----------------:|-----------------:|:----------------------------------------------------------|
| AirPods Pro 2  | Flipkart |         63 |       49 |          0.778 |                0 |              0   | throttled: host asked us to slow down earlier in this run |
| Galaxy S25     | Flipkart |         63 |       34 |          0.54  |                0 |              0   | throttled: host asked us to slow down earlier in this run |
| MacBook Air M4 | Amazon   |         63 |        0 |          0     |               63 |            nan   | throttled: host asked us to slow down earlier in this run |
| MacBook Air M4 | Flipkart |         63 |       49 |          0.778 |                0 |              0   | throttled: host asked us to slow down earlier in this run |
| iPhone 15      | Amazon   |         63 |        1 |          0.016 |                1 |             10.9 | blocked: bot challenge page; backing off until next run   |
| iPhone 15      | Flipkart |         63 |       49 |          0.778 |                0 |              0   | throttled: HTTP 429; skipping host until next run         |
| iPhone 16      | Amazon   |         63 |       17 |          0.27  |                1 |             10.9 | throttled: host asked us to slow down earlier in this run |
| iPhone 16      | Flipkart |         63 |       49 |          0.778 |                0 |              0   | throttled: host asked us to slow down earlier in this run |
| iPhone 17      | Amazon   |         63 |        2 |          0.032 |               56 |            622.6 | throttled: host asked us to slow down earlier in this run |
| iPhone 17      | Flipkart |         63 |       49 |          0.778 |                0 |              0   | throttled: host asked us to slow down earlier in this run |

## Before and after: the original 2025 scraper vs now

| | 2025 team scraper | Current collector |
|---|---|---|
| Method | search results pages | fixed product pages, structured data first |
| Readings / attempts | 102 | 630 |
| Accepted as valid | 45% | 48% |

Why 2025 readings were rejected (same validation rules applied retroactively):

- rejected: no price parsed: 34
- rejected: placeholder 10,000 written on parse failure: 21
- rejected: outside plausible band 30,000-120,000: 1

The current collector's failures are mostly *blocks* (the retailer refusing automated access), which are recorded and retried, never stored as prices. The 2025 failures were *wrong values stored as data* (placeholders and other products' prices).
