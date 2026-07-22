#!/usr/bin/env bash
# Deploy CogniCall to target environment
set -euo pipefail

ENVIRONMENT="${1:-staging}"
echo "Deploying CogniCall to ${ENVIRONMENT}..."

docker compose -f docker-compose.yml -f "docker-compose.${ENVIRONMENT}.yml" build
docker compose -f docker-compose.yml -f "docker-compose.${ENVIRONMENT}.yml" up -d

echo "Deployment to ${ENVIRONMENT} complete."
