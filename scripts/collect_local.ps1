# Daily local collection. Data.Dubai blocks GitHub-hosted runners, so the
# collection runs on a local machine instead.
#
# Saves the latest feed into data/archive/ and rebuilds every output.
# Run it by hand:
#     powershell -ExecutionPolicy Bypass -File scripts\collect_local.ps1
# Add -Push to also commit and push the new data (needs git credentials):
#     powershell -ExecutionPolicy Bypass -File scripts\collect_local.ps1 -Push
# Register it as a daily Windows task (06:30) with Register-ScheduledTask or schtasks.
# The feed keeps about three weeks, so missing a few days loses nothing.

param([switch]$Push)

# Native tools (python, git) write warnings and progress to stderr. Under "Stop",
# Windows PowerShell 5.1 would treat that as a failure, so every step checks
# $LASTEXITCODE instead.
$ErrorActionPreference = "Continue"
$repo = Split-Path -Parent $PSScriptRoot
Set-Location $repo
$py = Join-Path $repo ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { $py = "python" }
$env:PYTHONIOENCODING = "utf-8"
$log = Join-Path $repo "data\archive\collect_local.log"
"=== $(Get-Date -Format 'yyyy-MM-dd HH:mm') ===" | Out-File -Append -Encoding utf8 $log
& $py run_all.py *>&1 | Out-File -Append -Encoding utf8 $log
if ($LASTEXITCODE -ne 0) { throw "run_all.py failed, see $log" }

if ($Push) {
    # Only push data that passes the tests (e.g. no new unmapped category).
    & $py -m pytest -q *>&1 | Out-File -Append -Encoding utf8 $log
    if ($LASTEXITCODE -ne 0) { throw "tests failed, not pushing; see $log" }
    $paths = @("data/archive", "results", "powerbi/data", "report/figures",
               "report/memo.md", "report/kpi_reconciliation.csv")
    git add -- $paths *>&1 | Out-File -Append -Encoding utf8 $log
    git diff --cached --quiet
    if ($LASTEXITCODE -eq 0) {
        "No new incidents to push." | Out-File -Append -Encoding utf8 $log
    } else {
        git commit -m "Incident collection $(Get-Date -Format yyyy-MM-dd)" -- $paths *>&1 | Out-File -Append -Encoding utf8 $log
        git pull --rebase --autostash *>&1 | Out-File -Append -Encoding utf8 $log
        git push *>&1 | Out-File -Append -Encoding utf8 $log
        if ($LASTEXITCODE -ne 0) { throw "git push failed, see $log" }
    }
}
