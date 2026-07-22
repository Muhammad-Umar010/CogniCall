# CogniCall Backend API

FastAPI-based REST and WebSocket API for the CogniCall AI Voice Workforce Platform.

## Architecture

Clean architecture with modular domain modules:

```
app/
├── core/           # Config, database, security, logging
├── api/v1/         # Versioned API routes
├── modules/        # Domain modules (auth, billing, agents, etc.)
├── middleware/     # Request/response middleware
├── models/         # SQLAlchemy ORM models
├── schemas/        # Shared Pydantic schemas
└── utils/          # Shared utilities
```

## Modules

| Module | Description |
|--------|-------------|
| `auth` | JWT + OAuth authentication, RBAC |
| `billing` | Pluggable payment providers (Paddle, Lemon Squeezy, PayPal, Stripe) |
| `integrations` | CRM and telephony integrations |
| `websocket` | Real-time call monitoring and events |
| `analytics` | Call metrics and reporting |
| `agents` | AI voice agent management |
| `calls` | Call orchestration and recording |
| `tenants` | Multi-tenant isolation |
| `users` | User management |
| `handoff` | Human agent escalation |

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp ../.env.example ../.env
alembic upgrade head
uvicorn app.main:app --reload
```

API docs: http://localhost:8000/docs

## Testing

```bash
pytest tests/ -v --cov=app
```
