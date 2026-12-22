# OzvyXCoderTeam installer for Windows: bootstrap, then the full-screen TUI.
$ErrorActionPreference = "Stop"

$RepoUrl = if ($env:OZVYX_REPO_URL) { $env:OZVYX_REPO_URL } else { "https://github.com/mixailneAI/OzvyXCoderTeam.git" }
$AppDir  = if ($env:OZVYX_APP_DIR) { $env:OZVYX_APP_DIR } else { Join-Path $env:LOCALAPPDATA "OzvyXCoderTeam" }
$BinDir  = Join-Path $env:USERPROFILE "bin"

function Say($m) { Write-Host "==> $m" }

if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
  throw "winget is required (App Installer from Microsoft Store)."
}
function Ensure($cmd, $wingetId) {
  if (-not (Get-Command $cmd -ErrorAction SilentlyContinue)) {
    Say "installing $wingetId..."
    winget install --silent --accept-package-agreements --accept-source-agreements --id $wingetId
    $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" +
                [Environment]::GetEnvironmentVariable("Path", "User")
  }
}
Ensure git "Git.Git"
if (-not (Get-Command py -ErrorAction SilentlyContinue) -and
    -not (Get-Command python -ErrorAction SilentlyContinue)) {
  Ensure python "Python.Python.3.12"
}
if (Get-Command py -ErrorAction SilentlyContinue) { $PyCmd = "py"; $PyArgs = @("-3") }
else { $PyCmd = "python"; $PyArgs = @() }
& $PyCmd @PyArgs -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)"
if ($LASTEXITCODE -ne 0) { throw "Python 3.11+ is required." }

if ((Test-Path (Join-Path $AppDir "main.py")) -and (Test-Path (Join-Path $AppDir "pyproject.toml"))) {
  Say "using existing checkout: $AppDir"
} else {
  Say "cloning into $AppDir..."
  git clone --quiet --depth 1 $RepoUrl $AppDir
}

Say "preparing environment..."
& $PyCmd @PyArgs -m venv (Join-Path $AppDir ".venv")
$VenvPy = Join-Path $AppDir ".venv\Scripts\python.exe"
& $VenvPy -m pip install --quiet --upgrade pip
& $VenvPy -m pip install --quiet rich

$UserPath = [Environment]::GetEnvironmentVariable("Path", "User")
if ($UserPath -notlike "*$BinDir*") {
  [Environment]::SetEnvironmentVariable("Path", "$UserPath;$BinDir", "User")
  $env:Path += ";$BinDir"
}

Push-Location $AppDir
& $VenvPy -m ui.install_view @args
Pop-Location

Say "launching ozvyxcoder..."
& $VenvPy (Join-Path $AppDir "main.py")
