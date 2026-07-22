# CogniCall Architecture

## System Overview

CogniCall is a multi-service SaaS platform built as a monorepo with clean architecture principles.

```
┌──────────────────────────────────────────────────────────────────┐
│                         Client Layer                             │
│  Next.js Web App (apps/web) — Dashboard, Agent Builder, Analytics│
└──────────────────────────┬───────────────────────────────────────┘
                           │ REST + WebSocket
┌──────────────────────────▼───────────────────────────────────────┐
│                      API Gateway Layer                           │
│  FastAPI Backend (backend/) — Auth, Billing, Integrations, Calls │
└──────────┬───────────────────────────────┬───────────────────────┘
           │                               │
┌──────────▼──────────┐         ┌──────────▼──────────┐
│   AI Services       │         │   Data Layer        │
│   (ai-services/)    │         │   PostgreSQL + Redis│
│   STT/LLM/TTS       │         │   Supabase Storage  │
└─────────────────────┘         └─────────────────────┘
```

## Design Principles

1. **Clean Architecture** — Domain modules with clear boundaries (router → service → repository)
2. **Multi-Tenancy** — Tenant isolation at database and middleware layers
3. **Provider Abstraction** — Pluggable payment gateways and AI providers
4. **API Versioning** — All routes under `/api/v1/` for backward compatibility
5. **Event-Driven** — WebSocket events for real-time call monitoring

## Module Map

| Module | Location | Responsibility |
|--------|----------|----------------|
| Auth | `backend/app/modules/auth/` | JWT + OAuth, RBAC |
| Billing | `backend/app/modules/billing/` | Pluggable payments |
| Agents | `backend/app/modules/agents/` | AI agent CRUD + deploy |
| Calls | `backend/app/modules/calls/` | Call orchestration |
| WebSocket | `backend/app/modules/websocket/` | Real-time events |
| Analytics | `backend/app/modules/analytics/` | Metrics & reporting |
| Integrations | `backend/app/modules/integrations/` | CRM + telephony |
| Handoff | `backend/app/modules/handoff/` | Human escalation |

## Payment Architecture

```
BillingService
    └── PaymentProviderProtocol (abstract)
            ├── PaddleProvider (primary)
            ├── LemonSqueezyProvider (alternative)
            ├── PayPalProvider
            └── StripeProvider (future)
```

Provider selected via `PAYMENT_PROVIDER` environment variable. No business logic depends on a specific gateway.

## Scalability

- **Horizontal scaling** — Stateless API and AI service replicas behind load balancer
- **WebSocket** — Redis pub/sub for cross-instance event broadcasting (TODO)
- **Database** — Connection pooling (pool_size=20), read replicas for analytics (TODO)
- **AI Services** — Separate microservice for independent scaling of voice processing

## Security

- JWT access + refresh token rotation
- OAuth 2.0 (Google, Microsoft)
- Tenant isolation middleware
- Audit logging on mutating operations
- Secrets via environment variables / K8s secrets
