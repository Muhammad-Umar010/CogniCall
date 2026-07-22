# Contributing to CogniCall

## Development Setup

1. Fork and clone the repository
2. Copy `.env.example` to `.env`
3. Start infrastructure: `docker compose up -d postgres redis`
4. Install dependencies and run migrations
5. Start dev servers: `npm run dev`

## Code Style

- **Python**: Ruff formatter/linter, type hints required
- **TypeScript**: ESLint + Prettier, strict mode
- **Commits**: Conventional commits (`feat:`, `fix:`, `docs:`, etc.)

## Architecture Rules

1. Business logic lives in `service.py`, not in routers
2. All API routes are versioned under `/api/v1/`
3. Payment operations go through `PaymentProviderProtocol` — never call provider APIs directly
4. All database queries must be tenant-scoped
5. New modules follow the pattern: `router.py`, `service.py`, `schemas.py`

## Pull Request Process

1. Create a feature branch from `develop`
2. Write tests for new functionality
3. Ensure CI passes (lint + tests)
4. Request review from a maintainer
