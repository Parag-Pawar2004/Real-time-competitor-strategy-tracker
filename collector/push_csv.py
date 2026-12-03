"""
Forward the newest run's readings from data/real/observations.csv to a
deployed API, so the hosted dashboard and the repository dataset stay in step
without scraping twice.

    python -m collector.push_csv https://your-api.onrender.com
"""

from __future__ import annotations

import csv
import os
import sys
from pathlib import Path

from collector.live import push_observation

DATA = Path(__file__).resolve().parent.parent / "data" / "real" / "observations.csv"


def main() -> None:
    if len(sys.argv) < 2 or not DATA.exists():
        raise SystemExit("usage: python -m collector.push_csv API_URL (and data/real/observations.csv must exist)")
    rows = list(csv.DictReader(DATA.open(encoding="utf-8")))
    if not rows:
        return
    latest = rows[-1]["run_id"]
    sent = 0
    for row in (r for r in rows if r["run_id"] == latest):
        ok, message = push_observation(sys.argv[1], os.getenv("COLLECTOR_TOKEN"), {
            "model": row["model"], "source": row["source"], "price": float(row["price"]),
            "rating": float(row["rating"]) if row["rating"] else None,
            "review_count": int(float(row["review_count"])) if row["review_count"] else None,
            "review_text": None, "url": row["url"], "observed_at": row["observed_at"],
        })
        sent += ok
        print(("ok    " if ok else "fail  ") + f"{row['model']} {row['source']}: {message}")
    print(f"pushed {sent} readings from run {latest}")


if __name__ == "__main__":
    main()
