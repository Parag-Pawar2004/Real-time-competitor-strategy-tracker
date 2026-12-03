"""Git-scraping store: append-only CSVs, run log, review de-duplication."""

from __future__ import annotations

import csv

from collector.live import Target, collect_once, validate
from collector.parsers import ParsedListing, parse
from collector.repo_store import RepoStore

from .test_collector import fake_fetcher, fake_targets, page, settings_stub


def rows(path):
    return list(csv.DictReader(path.open(encoding="utf-8")))


def test_run_writes_observations_and_logs_every_target(tmp_path):
    store = RepoStore(tmp_path)
    summary = collect_once(store, settings_stub(), trigger="test",
                           targets=fake_targets(), fetcher=fake_fetcher())
    observations = rows(store.observations)
    runs = rows(store.runs)

    assert summary["stored"] == len(observations) == 3
    # Every target is logged, failures included: that is what the
    # data-quality scorecard is computed from.
    assert len(runs) == len(fake_targets())
    assert {r["status"] for r in runs} == {"ok", "blocked", "throttled"}
    assert all(r["run_id"] == summary["run_id"] for r in observations)


def test_second_run_appends_and_uses_last_price_for_jump_guard(tmp_path):
    store = RepoStore(tmp_path)
    collect_once(store, settings_stub(), targets=fake_targets(), fetcher=fake_fetcher())
    store2 = RepoStore(tmp_path)
    assert store2.latest_price("iPhone 16", "Amazon") == {"price": 69_900.0}
    collect_once(store2, settings_stub(), targets=fake_targets(), fetcher=fake_fetcher())
    assert len(rows(store2.observations)) == 6
    assert len(rows(store2.runs)) == 10


def test_reviews_are_deduplicated_across_runs(tmp_path):
    store = RepoStore(tmp_path)
    target = Target("iPhone 16", "Amazon", "u")
    review = {"rating": 5.0, "title": "Great", "text": "Battery lasts all day", "date": ""}
    assert store.record_reviews(target, [review, review], "2026-12-01T00:00:00+00:00") == 1
    assert RepoStore(tmp_path).record_reviews(target, [review], "2026-12-02T00:00:00+00:00") == 0


def test_per_target_price_band():
    earbuds = Target("AirPods Pro 2", "Flipkart", "u", expect=("AirPods Pro",),
                     category="Earbuds", min_price=10_000, max_price=35_000)
    ok = ParsedListing(price=17_990, title="Apple AirPods Pro (2nd generation)")
    too_high = ParsedListing(price=79_900, title="Apple AirPods Pro (2nd generation)")
    assert validate(earbuds, ok, None) is None
    assert "outside plausible band" in validate(earbuds, too_high, None)


def test_amazon_review_snippets_are_parsed():
    html = page("amazon_product.html") + """
      <div data-hook="review">
        <i data-hook="review-star-rating"><span>4.0 out of 5 stars</span></i>
        <a data-hook="review-title"><span>4.0 out of 5 stars</span> <span>Good camera</span></a>
        <span data-hook="review-date">Reviewed in India on 2 November 2026</span>
        <span data-hook="review-body"><span>Camera is great, battery is average.</span></span>
      </div>"""
    listing = parse("Amazon", html)
    assert listing.reviews and listing.reviews[0]["rating"] == 4.0
    assert "battery" in listing.reviews[0]["text"]


def test_flipkart_error_page_is_a_site_error_not_a_parse_failure():
    listing = parse("Flipkart", page("flipkart_error.html"))
    assert listing.site_error and listing.price is None


def test_flipkart_mrp_and_offer_price_from_price_block():
    listing = parse("Flipkart", page("flipkart_price_block.html"))
    assert listing.price == 19_990
    assert listing.mrp == 23_900          # not the 9,999 of a "similar product"
    assert listing.offer_price == 18_990


def test_schema_growth_rewrites_header_once(tmp_path):
    from collector.repo_store import _append
    path = tmp_path / "x.csv"
    _append(path, ["a", "b"], [{"a": 1, "b": 2}])
    _append(path, ["a", "b", "c"], [{"a": 3, "b": 4, "c": 5}])
    assert rows(path) == [{"a": "1", "b": "2", "c": ""}, {"a": "3", "b": "4", "c": "5"}]
