$ErrorActionPreference = "Continue"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

Write-Host "Starting DukaanSathi AI Backend on http://127.0.0.1:8000 ..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$root\backend'; .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload --reload-dir app"

Write-Host "Starting DukaanSathi AI Frontend on http://127.0.0.1:5173 ..." -ForegroundColor Green
Set-Location "$root\frontend"
node .\node_modules\vite\bin\vite.js --host 127.0.0.1 --port 5173
