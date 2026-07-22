.PHONY: help dev build test lint docker-up docker-down db-migrate db-seed clean

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

dev: ## Start all services in development mode
	docker compose up -d postgres redis
	npm run dev

build: ## Build all applications
	npm run build
	cd backend && pip install -r requirements.txt
	cd ai-services && pip install -r requirements.txt

test: ## Run all tests
	cd backend && pytest
	cd ai-services && pytest
	npm run test --workspaces --if-present

lint: ## Run linters
	cd backend && ruff check .
	cd ai-services && ruff check .
	npm run lint --workspaces --if-present

docker-up: ## Start Docker containers
	docker compose up -d

docker-down: ## Stop Docker containers
	docker compose down

docker-build: ## Build Docker images
	docker compose build

db-migrate: ## Run database migrations
	cd backend && alembic upgrade head

db-seed: ## Seed database with sample data
	python scripts/db/seed.py

clean: ## Remove build artifacts and caches
	rm -rf apps/web/.next apps/web/node_modules
	rm -rf backend/__pycache__ backend/.pytest_cache
	rm -rf ai-services/__pycache__ ai-services/.pytest_cache
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
