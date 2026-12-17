param([switch]$LoadDemo)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root
$launcher = Get-Command py -ErrorAction SilentlyContinue
$python = Get-Command python -ErrorAction SilentlyContinue
if (-not $launcher -and -not $python) { throw "Python 3.11 or newer is required." }
if (-not (Test-Path ".venv\Scripts\python.exe")) {
  if ($launcher) { & $launcher.Source -3.11 -m venv .venv } else { & $python.Source -m venv .venv }
}
$venv = Join-Path $Root ".venv\Scripts\python.exe"
& $venv -m pip install --upgrade pip
& $venv -m pip install -r requirements.txt
& $venv -m backend.seed_demo
if ($LoadDemo) { Write-Host "Demonstration corpus loaded." -ForegroundColor Green }
Write-Host "Setup complete. Run .\run.ps1" -ForegroundColor Green
