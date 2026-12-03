#!/usr/bin/env bash
# macOS/Linux version of collect_local.ps1. Cron example (10:05 and 20:05):
#   5 10,20 * * * cd /path/to/repo && ./scripts/collect_local.sh >> collect.log 2>&1
set -euo pipefail
cd "$(dirname "$0")/.."
git pull --rebase --quiet
PY=$( [ -x .venv/bin/python ] && echo .venv/bin/python || echo python3 )
"$PY" -m collector.collect --source live --to-repo data/real --allow-empty
git add data/real
if ! git diff --cached --quiet; then
  git commit -m "data: local collection run [skip ci]" && git push
else
  echo "No new data."
fi
