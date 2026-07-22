# ADR-001: Pluggable Payment Provider Architecture

## Status
Accepted

## Context
CogniCall needs billing integration but must not depend on a single payment gateway. Different markets and customer preferences require flexibility between Paddle, Lemon Squeezy, PayPal, and future Stripe.

## Decision
Implement a `PaymentProviderProtocol` abstract interface with adapter classes per provider. A factory resolves the active provider from `PAYMENT_PROVIDER` env var.

## Consequences
- Easy to add new providers without changing billing business logic
- Provider-specific webhook handling is isolated in adapters
- Testing can use mock providers

---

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
Every table includes `tenant_id` FK. Middleware extracts tenant from JWT. All queries are tenant-scoped.

## Consequences
- Simple and effective isolation
- Future: PostgreSQL row-level security as additional layer
