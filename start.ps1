param(
    [switch]$RebuildFrontend,
    [int]$Port = 8000
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

if ($RebuildFrontend -or -not (Test-Path "$Root\frontend\dist\index.html")) {
    Write-Host "Building React frontend..." -ForegroundColor Cyan
    Push-Location "$Root\frontend"
    npm run build
    Pop-Location
}

Write-Host "Starting PauseGraph v1.0 on http://127.0.0.1:$Port ..." -ForegroundColor Green
$env:PYTHONPATH = "$Root\backend"
& "$Root\.venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port $Port
