# Deploy CogniCall (Windows)
param(
    [string]$Environment = "staging"
)

Write-Host "Deploying CogniCall to $Environment..." -ForegroundColor Cyan

docker compose -f docker-compose.yml -f "docker-compose.$Environment.yml" build
docker compose -f docker-compose.yml -f "docker-compose.$Environment.yml" up -d

Write-Host "Deployment to $Environment complete." -ForegroundColor Green
