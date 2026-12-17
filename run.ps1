$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root
$venv = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $venv)) { throw "Run .\setup.ps1 first." }
& $venv -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
