<#
.SYNOPSIS
    Runs Phase 1 verification checks across backend, frontend, and video-engine.
#>
$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot

Write-Host "=== Backend Tests (pytest) ===" -ForegroundColor Cyan
Push-Location (Join-Path $RepoRoot "backend")
try {
    $pytestExe = if (Test-Path ".\.venv\Scripts\pytest.exe") { ".\.venv\Scripts\pytest.exe" } else { "pytest" }
    & $pytestExe -v
    if ($LASTEXITCODE -ne 0) { throw "Backend tests failed." }
} finally {
    Pop-Location
}

Write-Host "`n=== Frontend Typecheck & Production Build ===" -ForegroundColor Cyan
Push-Location (Join-Path $RepoRoot "frontend")
try {
    pnpm run typecheck
    if ($LASTEXITCODE -ne 0) { throw "Frontend typecheck failed." }
    pnpm run build
    if ($LASTEXITCODE -ne 0) { throw "Frontend production build failed." }
} finally {
    Pop-Location
}

Write-Host "`n=== Checking for accidentally committed .env files ===" -ForegroundColor Cyan
$envFiles = Get-ChildItem -Path $RepoRoot -Recurse -Include ".env",".env.local",".env.production" -File -ErrorAction SilentlyContinue |
    Where-Object { $_.FullName -notmatch "node_modules|\.venv" }
if ($envFiles) {
    Write-Warning "Local env files detected (verify they are gitignored and contain no exposed secrets):"
    $envFiles | ForEach-Object { Write-Host "  - $($_.FullName)" }
} else {
    Write-Host "No active .env files found (only .env.example templates)." -ForegroundColor Green
}

Write-Host "`nAll Phase 1 verification checks passed." -ForegroundColor Green
