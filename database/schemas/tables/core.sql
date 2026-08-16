-- CogniCall schema reference (PostgreSQL)
-- Authoritative migrations: backend/alembic/versions/

-- Core tables (001_initial)
-- tenants, users, agents, calls

-- Enterprise tables (002_enterprise_tables)
-- subscriptions, integrations, audit_logs, handoff_queue

-- Row-level security policies (future)
-- ALTER TABLE agents ENABLE ROW LEVEL SECURITY;
-- CREATE POLICY tenant_isolation ON agents
--   USING (tenant_id = current_setting('app.current_tenant_id')::uuid);
