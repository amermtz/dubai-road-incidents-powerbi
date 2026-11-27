# Daily local collection (fallback if the GitHub Actions collector is blocked).
#
# Saves the latest feed into data/archive/ and rebuilds every output.
# Run it by hand:
#     powershell -ExecutionPolicy Bypass -File scripts\collect_local.ps1
# Or register it once as a daily Windows task (06:30):
#     schtasks /Create /SC DAILY /ST 06:30 /TN "DubaiIncidentsCollect" `
#       /TR "powershell -ExecutionPolicy Bypass -File \"<repo>\scripts\collect_local.ps1\""
# The feed keeps about three weeks, so missing a few days loses nothing.

$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
Set-Location $repo
$py = Join-Path $repo ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { $py = "python" }
$env:PYTHONIOENCODING = "utf-8"
$log = Join-Path $repo "data\archive\collect_local.log"
"=== $(Get-Date -Format 'yyyy-MM-dd HH:mm') ===" | Out-File -Append -Encoding utf8 $log
& $py run_all.py *>&1 | Out-File -Append -Encoding utf8 $log
if ($LASTEXITCODE -ne 0) { throw "run_all.py failed, see $log" }
