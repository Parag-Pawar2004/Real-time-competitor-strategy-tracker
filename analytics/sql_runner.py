"""Run every documented query in analytics/sql against the warehouse.

Writes each result to bi/exports/sql/<query>.csv and a readable report,
reports/sql_results.md, with the question, the technique, the SQL and the
live result on the current real data.
"""

from __future__ import annotations

import sqlite3

import pandas as pd

from . import config

SQL_DIR = config.ROOT / "analytics" / "sql"


def parse_header(text: str) -> dict:
    meta = {}
    for line in text.splitlines():
        if not line.startswith("--"):
            break
        key, _, value = line[2:].strip().partition(":")
        meta[key.strip().lower()] = value.strip()
    return meta


def run_all() -> list[dict]:
    out_dir = config.BI_EXPORTS / "sql"
    out_dir.mkdir(parents=True, exist_ok=True)
    results = []
    with sqlite3.connect(config.WAREHOUSE) as connection:
        for path in sorted(SQL_DIR.glob("[0-9]*.sql")):
            text = path.read_text()
            meta = parse_header(text)
            frame = pd.read_sql_query(text, connection)
            frame.to_csv(out_dir / f"{path.stem}.csv", index=False)
            results.append({"name": path.stem, "question": meta.get("question", ""),
                            "business_use": meta.get("business use", ""),
                            "technique": meta.get("technique", ""), "rows": int(len(frame)),
                            "sql": text, "preview": frame.head(10)})
    write_report(results)
    return [{k: v for k, v in r.items() if k not in ("sql", "preview")} for r in results]


def write_report(results: list[dict]) -> None:
    lines = [
        "# SQL analysis on the scraped dataset",
        "",
        "Each query answers one business question against the star-schema warehouse "
        "(`analytics/warehouse.py`) built from the real scraped data in `data/real/`. "
        "Results below are regenerated daily by the analytics workflow; "
        "full outputs are in `bi/exports/sql/`. A query with 0 rows needs more history "
        "(for example, a day-over-day change needs at least two days).",
        "",
        "| # | Question | Technique | Rows |",
        "|---|---|---|---|",
    ]
    for r in results:
        lines.append(f"| [{r['name'][:2]}](#{r['name']}) | {r['question']} | {r['technique']} | {r['rows']} |")
    for r in results:
        lines += ["", f"<a id=\"{r['name']}\"></a>", f"## {r['name'][:2]}. {r['question']}", "",
                  f"*Why it matters:* {r['business_use']}  ", f"*Technique:* {r['technique']}", "",
                  "<details><summary>SQL</summary>", "", "```sql", r["sql"].strip(), "```", "", "</details>", ""]
        if r["preview"].empty:
            lines.append("_No rows yet on the current data._")
        else:
            lines.append(r["preview"].to_markdown(index=False))
            if r["rows"] > 10:
                lines.append(f"\n_Showing 10 of {r['rows']} rows._")
    config.REPORTS.mkdir(parents=True, exist_ok=True)
    (config.REPORTS / "sql_results.md").write_text("\n".join(lines) + "\n")
