$ErrorActionPreference = "Continue"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

Write-Host "Starting DukaanSathi AI (Backend + Frontend) via run-app.mjs ..." -ForegroundColor Green
node run-app.mjs
