#!/usr/bin/env bash
# Start local development environment
set -euo pipefail

echo "Starting CogniCall development environment..."

docker compose up -d postgres redis
echo "Waiting for PostgreSQL..."
sleep 5

cd backend && alembic upgrade head && cd ..
echo "Database migrated."

echo "CogniCall dev environment ready."
echo "  Frontend:    http://localhost:3000"
echo "  Backend API: http://localhost:8000"
echo "  AI Services: http://localhost:8001"
echo ""
echo "Run 'npm run dev' to start all services."
