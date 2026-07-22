-- CogniCall PostgreSQL initialization
-- Extensions and base configuration

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";

-- Enable row-level security for multi-tenancy (applied per-table in migrations)
-- ALTER TABLE tenants ENABLE ROW LEVEL SECURITY;
