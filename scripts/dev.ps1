<#
.SYNOPSIS
    Starts the FrameTest AI FastAPI backend and Next.js frontend in separate PowerShell windows.
.NOTES
    Requires backend/.venv and frontend/node_modules to be installed first.
#>
$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot

Write-Host "Starting FrameTest AI Backend (http://127.0.0.1:8000)..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList @(
    "-NoExit",
    "-Command",
    "Set-Location '$RepoRoot\backend'; if (Test-Path '.\.venv\Scripts\Activate.ps1') { . '.\.venv\Scripts\Activate.ps1' }; uvicorn app.main:app --reload --host 127.0.0.1 --port 8000"
)

Write-Host "Starting FrameTest AI Frontend (http://localhost:3000)..." -ForegroundColor Green
Start-Process powershell -ArgumentList @(
    "-NoExit",
    "-Command",
    "Set-Location '$RepoRoot\frontend'; pnpm dev"
)

Write-Host "Both servers launched." -ForegroundColor Yellow
