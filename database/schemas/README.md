# Database Schema

## Entity Relationship

```
Tenant (1) ──── (N) User
Tenant (1) ──── (N) Agent
Tenant (1) ──── (N) Call
Agent  (1) ──── (N) Call
```

## Tables

| Table | Description |
|-------|-------------|
| `tenants` | Organization accounts with plan and billing |
| `users` | User accounts scoped to a tenant |
| `agents` | AI voice agent configurations |
| `calls` | Call records with transcripts and recordings |

See `backend/alembic/versions/` for migration history.
