# Developer Onboarding

Welcome to CogniCall! Follow these steps to get your development environment running.

## Prerequisites

- Node.js 20+
- Python 3.12+
- Docker Desktop
- Git

## Setup (15 minutes)

### 1. Clone and configure

```bash
git clone <repo-url>
cd cognicall
cp .env.example .env
```

### 2. Start infrastructure

```bash
docker compose up -d postgres redis
```

### 3. Backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements-dev.txt
alembic upgrade head
uvicorn app.main:app --reload
```

### 4. Frontend

```bash
cd apps/web
npm install
npm run dev
```

### 5. AI Services (optional)

```bash
cd ai-services
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 8001
```

## Key URLs

| Service | URL |
|---------|-----|
| Frontend | http://localhost:3000 |
| Backend API | http://localhost:8000 |
| API Docs | http://localhost:8000/docs |
| AI Services | http://localhost:8001 |

## Architecture Quick Reference

- **Backend modules**: `backend/app/modules/` — each has `router.py`, `service.py`, `schemas.py`
- **Repositories**: `backend/app/repositories/` — data access with tenant scoping
- **Frontend pages**: `apps/web/src/app/` — App Router with route groups
- **AI prompts**: `prompts/` — loaded by `ai-services/app/utils/prompt_loader.py`
- **Payment providers**: `backend/app/modules/billing/providers/` — pluggable adapters

## Next Steps

1. Read [Architecture Overview](../architecture/README.md)
2. Review [API Reference](../api/README.md)
3. Check [Contributing Guide](../guides/contributing.md)
