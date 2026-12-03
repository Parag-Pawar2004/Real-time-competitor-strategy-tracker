"""
Experiment tracking and reproducibility.

Every analytics run is tied to the exact dataset it used (a SHA-256
fingerprint of the CSVs in data/real) and the git commit of the code.

* MLflow (SQLite store in ./mlruns, not committed): one run per module with
  its parameters and headline metrics - browse with `mlflow ui`.
* models/registry.json (committed): the latest result of every module, its
  data fingerprint and commit, so anyone can see what produced each number
  and rerun it (`python -m analytics.run_all`).
"""

from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone

from . import config


def git_commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=config.ROOT,
                              capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def _numbers(result: dict, prefix: str = "") -> dict:
    out = {}
    for key, value in result.items():
        if isinstance(value, bool):
            out[prefix + key] = float(value)
        elif isinstance(value, (int, float)):
            out[prefix + key] = float(value)
        elif isinstance(value, dict) and key in ("progress",):
            out.update(_numbers(value, prefix + key + "_"))
    return out


def log(results: dict, fingerprint: dict) -> dict:
    commit = git_commit()
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    try:
        import mlflow

        config.MLFLOW_DIR.mkdir(parents=True, exist_ok=True)
        mlflow.set_tracking_uri(f"sqlite:///{config.MLFLOW_DIR / 'mlflow.db'}")
        mlflow.set_experiment("competitor-tracker-analytics")
        for module, result in results.items():
            with mlflow.start_run(run_name=module):
                mlflow.set_tags({"module": module, "status": result.get("status", ""), "git_commit": commit,
                                 **{f"data_{k}": v for k, v in fingerprint.items()}})
                metrics = _numbers(result)
                if module == "forecasting" and result.get("status") == "ready":
                    for row in result["leaderboard"]:
                        metrics[f"mae_{row['method']}"] = row["mae_rupees"]
                if metrics:
                    mlflow.log_metrics(metrics)
        tracker = "mlflow"
    except ImportError:
        tracker = "registry only (mlflow not installed)"
    except Exception as error:  # tracking must never break the analytics run
        tracker = f"registry only (mlflow failed: {type(error).__name__})"

    registry = {"updated_at": now, "git_commit": commit, "data_fingerprint": fingerprint, "tracker": tracker,
                "modules": {m: {"status": r.get("status"), "headline": _numbers(r)} for m, r in results.items()}}
    config.REGISTRY.parent.mkdir(parents=True, exist_ok=True)
    config.REGISTRY.write_text(json.dumps(registry, indent=2, default=str))
    return registry
