# ADR-002: Separate AI Services Microservice

## Status
Accepted

## Context
Voice AI processing (STT, LLM, TTS) is compute-intensive and has different scaling characteristics than the CRUD API.

## Decision
Extract AI processing into a dedicated FastAPI microservice (`ai-services/`) communicating with the backend via internal HTTP.

## Consequences
- Independent scaling of voice processing workloads
- AI provider credentials isolated in AI service
- Additional network hop for voice operations

---

# ADR-003: Multi-Tenancy via Tenant ID Scoping

## Status
Accepted

## Context
Enterprise SaaS requires strict tenant isolation for data, billing, and agent configurations.

## Decision
Every table includes `tenant_id` FK. Middleware extracts tenant from JWT. All queries are tenant-scoped via repository layer.

## Consequences
- Simple and effective isolation
- Future: PostgreSQL row-level security as additional layer

---

# ADR-004: Repository Pattern for Data Access

## Status
Accepted

## Context
Services should not contain raw SQLAlchemy queries. Tenant scoping must be enforced consistently.

## Decision
Introduce `BaseRepository` with automatic tenant filtering. Each entity gets a dedicated repository class.

## Consequences
- Consistent tenant isolation in data layer
- Services remain focused on business logic
- Easier to mock in tests
