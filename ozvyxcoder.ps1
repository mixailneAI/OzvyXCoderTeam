# Dev launcher: run from the repo checkout (Windows).
$ErrorActionPreference = "Stop"
$Py = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $Py)) { $Py = "python" }
& $Py (Join-Path $PSScriptRoot "main.py") @args
exit $LASTEXITCODE
