# Start CogniCall development environment (Windows)
Write-Host "Starting CogniCall development environment..." -ForegroundColor Cyan

docker compose up -d postgres redis
Write-Host "Waiting for PostgreSQL..." -ForegroundColor Yellow
Start-Sleep -Seconds 5

Push-Location backend
alembic upgrade head
Pop-Location

Write-Host ""
Write-Host "CogniCall dev environment ready." -ForegroundColor Green
Write-Host "  Frontend:    http://localhost:3000"
Write-Host "  Backend API: http://localhost:8000"
Write-Host "  AI Services: http://localhost:8001"
Write-Host ""
Write-Host "Run 'npm run dev' to start all services."
