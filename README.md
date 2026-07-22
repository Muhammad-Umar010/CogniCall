# CogniCall

**Enterprise-grade AI Voice Workforce Platform** for BPOs, call centers, and enterprises.

CogniCall enables businesses to create, deploy, manage, and monitor AI voice agents that automate inbound and outbound phone calls — reducing manpower while improving scalability, availability, and operational efficiency.

## Features

- **AI Voice Agents** — Deploy thousands of concurrent AI agents for inbound/outbound calls
- **Multi-Tenancy** — Enterprise-grade tenant isolation and RBAC
- **Real-time Monitoring** — WebSocket-powered live call dashboards
- **Analytics** — Call metrics, agent performance, and operational insights
- **CRM Integrations** — Salesforce, HubSpot, Zendesk, and more
- **Human Handoff** — Seamless escalation to live agents
- **Pluggable Billing** — Paddle, Lemon Squeezy, PayPal, and Stripe-ready architecture
- **Enterprise Security** — JWT + OAuth, audit logging, encryption at rest

## Architecture

```
┌─────────────┐     ┌─────────────┐     ┌─────────────────┐
│   Next.js   │────▶│   FastAPI   │────▶│  AI Services    │
│   Frontend  │     │   Backend   │     │  (Voice/LLM)    │
└─────────────┘     └──────┬──────┘     └─────────────────┘
                           │
              ┌────────────┼────────────┐
              ▼            ▼            ▼
         PostgreSQL      Redis      Supabase
```

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | Next.js, TypeScript, Tailwind CSS, Shadcn UI |
| Backend | FastAPI, SQLAlchemy, Alembic |
| AI | OpenAI, ElevenLabs, Deepgram |
| Database | PostgreSQL, Redis |
| Auth | JWT + OAuth 2.0 |
| Storage | Supabase |
| Payments | Paddle, Lemon Squeezy, PayPal (Stripe-ready) |
| Realtime | WebSockets |
| Deployment | Docker, Docker Compose, GitHub Actions |

## Project Structure

```
CogniCall/
├── apps/web/              # Next.js frontend application
├── backend/               # FastAPI backend API
├── ai-services/           # AI voice processing microservice
├── packages/shared/       # Shared TypeScript types & utilities
├── database/              # Database init scripts & seeds
├── prompts/               # AI agent prompt templates
├── deployment/            # Kubernetes & nginx configs
├── infrastructure/        # Terraform IaC
├── scripts/               # Dev, deploy, and DB scripts
└── docs/                  # Architecture & API documentation
```

## Quick Start

### Prerequisites

- Node.js 20+
- Python 3.12+
- Docker & Docker Compose
- PostgreSQL 16+
- Redis 7+

### Local Development

```bash
# Clone and install
git clone https://github.com/your-org/cognicall.git
cd cognicall
cp .env.example .env

# Start infrastructure
docker compose up -d postgres redis

# Backend setup
cd backend
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
alembic upgrade head

# Frontend setup
cd ../apps/web
npm install
npm run dev

# Or run everything from root
npm install
npm run dev
```

### Docker (Full Stack)

```bash
docker compose up --build
```

- Frontend: http://localhost:3000
- Backend API: http://localhost:8000
- AI Services: http://localhost:8001
- API Docs: http://localhost:8000/docs

## Documentation

- [Architecture Overview](docs/architecture/README.md)
- [API Reference](docs/api/README.md)
- [Deployment Guide](docs/guides/deployment.md)
- [Contributing](docs/guides/contributing.md)

## License

Proprietary — All rights reserved.
