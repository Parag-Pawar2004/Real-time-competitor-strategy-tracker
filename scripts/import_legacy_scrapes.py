"""
Export the team's original 2025 scrapes to data/real/legacy_2025.csv.

The original project (Sep-Nov 2025) scraped Amazon and Flipkart *search*
pages into competitor_tracker.db. That database was removed from the working
tree in v2 but is still in git history. This script pulls it back out, keeps
every reading, and labels each one with the same validation the current
collector applies, so the data-quality report can show how many of the old
readings would have been rejected and why.

These rows are never used for pricing analysis or modelling: search-page
prices often belong to a different variant or an advert. They exist to make
the before/after comparison reproducible.

    python scripts/import_legacy_scrapes.py            # uses git history
    python scripts/import_legacy_scrapes.py path/to/competitor_tracker.db
"""

from __future__ import annotations

import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "real" / "legacy_2025.csv"
LEGACY_COMMIT = "2295839"  # last commit of the original project containing the DB

# Per-model plausible bands for the *tracked* variants (same as targets.json).
BANDS = {"iPhone 15": (30000, 120000), "iPhone 16": (35000, 130000), "iPhone 17": (45000, 160000)}


def legacy_db_path(argv: list[str]) -> Path:
    if len(argv) > 1:
        return Path(argv[1])
    tmp = Path(tempfile.mkdtemp()) / "competitor_tracker.db"
    blob = subprocess.run(
        ["git", "show", f"{LEGACY_COMMIT}:competitor_tracker.db"],
        cwd=ROOT, capture_output=True, check=True,
    ).stdout
    tmp.write_bytes(blob)
    return tmp


def verdict(row) -> str:
    if pd.isna(row["price"]):
        return "rejected: no price parsed"
    if row["price"] == 10000:
        return "rejected: placeholder 10,000 written on parse failure"
    low, high = BANDS.get(row["model"], (10000, 400000))
    if not low <= row["price"] <= high:
        return f"rejected: outside plausible band {low:,}-{high:,}"
    return "ok"


def main() -> None:
    connection = sqlite3.connect(legacy_db_path(sys.argv))
    frame = pd.read_sql(
        "SELECT extracted_at AS observed_at, model, site AS source, price, rating, "
        "review_count, url FROM dynamic_info ORDER BY extracted_at",
        connection,
    )
    frame["source"] = frame["source"].str.replace(".in", "", regex=False).str.replace(".com", "", regex=False).str.title()
    frame["collection_method"] = "search results page (2025 team scraper)"
    frame["validation"] = frame.apply(verdict, axis=1)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(OUT, index=False)
    print(f"wrote {len(frame)} rows to {OUT}")
    print(frame["validation"].value_counts().to_string())


if __name__ == "__main__":
    main()
