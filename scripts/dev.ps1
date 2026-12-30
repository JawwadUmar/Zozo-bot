$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent $PSScriptRoot
Set-Location $RootDir

$Python = Join-Path $RootDir "venv\Scripts\python.exe"
if (-not (Test-Path $Python)) {
    $Python = "python"
}

Write-Host "==> Starting FastAPI backend (reload) on http://127.0.0.1:8000" -ForegroundColor Cyan
$backend = Start-Process -FilePath $Python -ArgumentList "-m", "uvicorn", "app.api.main:app", "--reload", "--host", "127.0.0.1", "--port", "8000" -PassThru

try {
    Write-Host "==> Starting Vite dev server on http://127.0.0.1:5173" -ForegroundColor Cyan
    Push-Location (Join-Path $RootDir "frontend")
    npm run dev
    Pop-Location
} finally {
    if ($backend -and -not $backend.HasExited) {
        Stop-Process -Id $backend.Id -Force
    }
}
