# CogniCall Security Guidelines

## Authentication
- JWT access tokens expire in 30 minutes; refresh tokens in 7 days
- OAuth 2.0 for Google and Microsoft SSO
- Passwords hashed with bcrypt via passlib

## Multi-Tenancy
- All database queries scoped by `tenant_id`
- Tenant context extracted from JWT in middleware
- Cross-tenant access raises `TenantIsolationError`

## Data Protection
- Call recordings stored in Supabase with signed URLs
- Integration credentials encrypted at rest
- Audit logging on all mutating API operations

## Payment Security
- Webhook signatures verified per provider adapter
- No payment credentials stored in application database
- PCI compliance delegated to payment providers (Paddle, etc.)

## Infrastructure
- TLS termination at nginx/ingress layer
- Secrets managed via Kubernetes secrets or environment variables
- Database connections over SSL in production

## Recommendations
- Rotate JWT secret keys quarterly
- Enable PostgreSQL row-level security for defense in depth
- Implement rate limiting on auth endpoints (TODO)
- Add CSRF protection for web forms (TODO)
