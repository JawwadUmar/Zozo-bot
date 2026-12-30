$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent $PSScriptRoot
Set-Location $RootDir

Write-Host "==> Starting Zozo-bot local stack (SQLite)..." -ForegroundColor Cyan

$Python = Join-Path $RootDir "venv\Scripts\python.exe"
if (-not (Test-Path $Python)) {
    $Python = "python"
}

Write-Host "==> Running Alembic database migrations..."
& $Python -m alembic upgrade head

Write-Host "==> Seeding default filters, settings metadata, and profile..."
& $Python -m app.db.seed

$DistIndex = Join-Path $RootDir "frontend\dist\index.html"
if (-not (Test-Path $DistIndex)) {
    Write-Host "==> Building frontend production bundle..."
    Push-Location (Join-Path $RootDir "frontend")
    npm run build
    Pop-Location
}

Write-Host "==> Starting FastAPI server at http://127.0.0.1:8000" -ForegroundColor Green
& $Python -m uvicorn app.api.main:app --host 127.0.0.1 --port 8000
