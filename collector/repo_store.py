"""
Store live readings as append-only CSV files inside the repository.

This is the "git scraping" pattern: a scheduled GitHub Action runs the
collector, appends what it saw to CSV files and commits them. The repository
history then *is* the dataset: every reading is versioned, diffable and
attributable to the run that produced it, and nothing has to be deployed for
data to start accumulating.

Files written to the data directory (default ``data/real``):

``observations.csv``  one row per accepted price reading
``runs.csv``          one row per target per run, including every failure
                      (blocked, rejected, http_error ...). This is what the
                      data-quality scorecard is computed from.
``reviews.csv``       review snippets seen on product pages, de-duplicated

The class implements the small part of the ``Database`` interface that
``collector.live.collect_once`` uses, so the same collection code feeds the
API database, a remote API or these files.
"""

from __future__ import annotations

import csv
import hashlib
import uuid
from datetime import datetime, timezone
from pathlib import Path

OBSERVATION_FIELDS = [
    "observed_at", "run_id", "category", "model", "variant", "source", "price",
    "mrp", "rating", "review_count", "in_stock", "method", "title", "url",
    "offer_price",
]
RUN_FIELDS = [
    "run_id", "started_at", "trigger", "category", "model", "source", "status",
    "http_status", "price", "method", "message", "url",
]
REVIEW_FIELDS = [
    "review_id", "first_seen_at", "category", "model", "source", "rating",
    "title", "text", "review_date",
]

DEFAULT_DIR = Path(__file__).resolve().parent.parent / "data" / "real"


def _append(path: Path, fields: list[str], rows: list[dict]) -> None:
    if not rows:
        return
    if path.exists() and path.stat().st_size > 0:
        with path.open(newline="", encoding="utf-8") as handle:
            header = next(csv.reader(handle), [])
        if header != fields:
            # Schema grew (new columns are only ever appended): rewrite once
            # with the new header so old rows get empty values.
            existing = _read(path)
            path.write_text("", encoding="utf-8")
            _append(path, fields, existing)
    new_file = not path.exists() or path.stat().st_size == 0
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        if new_file:
            writer.writeheader()
        for row in rows:
            writer.writerow({k: ("" if row.get(k) is None else row.get(k)) for k in fields})


def _read(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


class RepoStore:
    def __init__(self, directory: Path | str | None = None):
        self.dir = Path(directory or DEFAULT_DIR)
        self.observations = self.dir / "observations.csv"
        self.runs = self.dir / "runs.csv"
        self.reviews = self.dir / "reviews.csv"
        self._run_id: str | None = None
        self._started: str | None = None
        self._trigger = ""
        self._last_cache: dict[tuple[str, str], dict] | None = None
        self._known_reviews: set[str] | None = None

    # ---- interface used by collect_once -------------------------------------

    def start_collection_run(self, trigger: str, target_count: int) -> str:
        self._run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:6]
        self._started = datetime.now(timezone.utc).isoformat(timespec="seconds")
        self._trigger = trigger
        return self._run_id

    def finish_collection_run(self, run_id: str, summary: dict) -> None:
        rows = []
        for result in summary.get("results", []):
            rows.append({**result, "run_id": run_id, "started_at": self._started, "trigger": self._trigger})
        _append(self.runs, RUN_FIELDS, rows)

    def latest_price(self, model: str, source: str) -> dict | None:
        if self._last_cache is None:
            self._last_cache = {}
            for row in _read(self.observations):
                self._last_cache[(row["model"], row["source"])] = {"price": float(row["price"])}
        return self._last_cache.get((model, source))

    def record_observation(self, observation: dict) -> bool:
        _append(self.observations, OBSERVATION_FIELDS, [{**observation, "run_id": self._run_id}])
        if self._last_cache is not None:
            self._last_cache[(observation["model"], observation["source"])] = {"price": observation["price"]}
        return True

    def record_reviews(self, target, reviews: list[dict], seen_at: str) -> int:
        """Append reviews not seen before. Returns how many were new."""
        if self._known_reviews is None:
            self._known_reviews = {row["review_id"] for row in _read(self.reviews)}
        new_rows = []
        for review in reviews:
            key = f"{target.model}|{target.source}|{review.get('text', '')[:400]}"
            review_id = hashlib.sha1(key.encode("utf-8")).hexdigest()[:16]
            if review_id in self._known_reviews:
                continue
            self._known_reviews.add(review_id)
            new_rows.append({
                "review_id": review_id, "first_seen_at": seen_at,
                "category": target.category, "model": target.model, "source": target.source,
                "rating": review.get("rating"), "title": review.get("title"),
                "text": review.get("text"), "review_date": review.get("date"),
            })
        _append(self.reviews, REVIEW_FIELDS, new_rows)
        return len(new_rows)
