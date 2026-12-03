"""Serve the outputs of the analytics layer (python -m analytics.run_all).

The analytics run on the real dataset committed under data/real; this router
only reads what the last run wrote, so it adds no load to the API.
"""

from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

ROOT = Path(__file__).resolve().parents[3]
REPORTS = ROOT / "reports"

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@router.get("/summary")
def summary() -> dict:
    path = REPORTS / "summary.json"
    if not path.exists():
        raise HTTPException(404, "No analytics run yet. Run `python -m analytics.run_all`.")
    data = json.loads(path.read_text())
    data.pop("series", None)  # the price history is served by /api/prices/history
    return data


@router.get("/figures/{name}")
def figure(name: str) -> FileResponse:
    path = (REPORTS / "figures" / name).resolve()
    if path.parent != (REPORTS / "figures").resolve() or path.suffix != ".png" or not path.exists():
        raise HTTPException(404, "Figure not found")
    return FileResponse(path, media_type="image/png")
