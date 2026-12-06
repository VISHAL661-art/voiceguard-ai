# VoiceGuard AI One-Command Local Launcher (No Docker Required)
$ErrorActionPreference = "Stop"

Write-Host "Starting VoiceGuard AI locally..." -ForegroundColor Cyan

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    (Get-Content ".env") -replace "^DATABASE_URL=postgresql.*", "DATABASE_URL=sqlite:///./voiceguard_local.db" | Set-Content ".env"
    Write-Host "Created .env configured for local SQLite mode." -ForegroundColor Yellow
}

$backendExe = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $backendExe)) {
    Write-Error "Virtual environment .venv not found. Run: python -m venv .venv; .\.venv\Scripts\pip.exe install -r requirements.txt"
}

Write-Host "Launching FastAPI Backend on http://localhost:8000 ..." -ForegroundColor Green
$backendProc = Start-Process -FilePath $backendExe `
    -ArgumentList "-m", "uvicorn", "src.backend.main:app", "--host", "127.0.0.1", "--port", "8000" `
    -WorkingDirectory $PSScriptRoot `
    -PassThru

Start-Sleep -Seconds 3

Write-Host "Launching React Frontend on http://localhost:5173 ..." -ForegroundColor Green
$frontendDir = Join-Path $PSScriptRoot "src\frontend"
$frontendProc = Start-Process -FilePath "npm.cmd" `
    -ArgumentList "run", "dev" `
    -WorkingDirectory $frontendDir `
    -PassThru

Write-Host ""
Write-Host "VoiceGuard AI is running!" -ForegroundColor Cyan
Write-Host "  Dashboard : http://localhost:5173"
Write-Host "  API Docs  : http://localhost:8000/docs"
Write-Host "  Health    : http://localhost:8000/health"
Write-Host ""
Write-Host "Press Enter in this window to stop both servers..." -ForegroundColor Yellow
Read-Host | Out-Null

Stop-Process -Id $backendProc.Id -ErrorAction SilentlyContinue
Stop-Process -Id $frontendProc.Id -ErrorAction SilentlyContinue
Write-Host "Stopped VoiceGuard AI." -ForegroundColor Gray
