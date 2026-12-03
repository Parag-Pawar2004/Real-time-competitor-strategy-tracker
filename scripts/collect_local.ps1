# Collect prices from your own PC into data/real and push them to GitHub.
#
# Why: Amazon shows a captcha to GitHub's cloud runners, so the scheduled
# workflow mostly gets Flipkart. A home connection usually isn't challenged,
# so running this once or twice a day fills in Amazon prices.
#
# One-time setup (PowerShell, in the repo folder):
#   python -m venv .venv; .\.venv\Scripts\pip install -r requirements.txt
# Run:
#   powershell -ExecutionPolicy Bypass -File scripts\collect_local.ps1
# Schedule (twice daily) with Windows Task Scheduler:
#   schtasks /Create /SC DAILY /ST 10:05 /TN "PriceCollector-AM" /TR "powershell -ExecutionPolicy Bypass -File %CD%\scripts\collect_local.ps1"
#   schtasks /Create /SC DAILY /ST 20:05 /TN "PriceCollector-PM" /TR "powershell -ExecutionPolicy Bypass -File %CD%\scripts\collect_local.ps1"

$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)

git pull --rebase --quiet
$python = if (Test-Path ".venv\Scripts\python.exe") { ".venv\Scripts\python.exe" } else { "python" }
& $python -m collector.collect --source live --to-repo data/real --allow-empty

git add data/real
git diff --cached --quiet
if ($LASTEXITCODE -ne 0) {
    git commit -m "data: local collection run [skip ci]"
    git push
} else {
    Write-Host "No new data."
}
