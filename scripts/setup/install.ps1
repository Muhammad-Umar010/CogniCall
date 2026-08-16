# CogniCall initial project setup (Windows)
Write-Host "Setting up CogniCall..." -ForegroundColor Cyan

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Created .env from .env.example" -ForegroundColor Green
}

Write-Host "Starting infrastructure..." -ForegroundColor Yellow
docker compose up -d postgres redis
Start-Sleep -Seconds 5

Write-Host "Installing backend dependencies..." -ForegroundColor Yellow
Push-Location backend
python -m venv .venv
& .\.venv\Scripts\pip install -r requirements-dev.txt
& .\.venv\Scripts\alembic upgrade head
Pop-Location

Write-Host "Installing frontend dependencies..." -ForegroundColor Yellow
npm install

Write-Host ""
Write-Host "Setup complete! Run 'npm run dev' to start." -ForegroundColor Green
