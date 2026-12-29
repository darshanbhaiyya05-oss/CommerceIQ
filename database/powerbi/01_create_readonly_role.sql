-- ============================================================================
-- CommerceIQ — database/powerbi/01_create_readonly_role.sql
-- Purpose : TEMPLATE ONLY — Optional dedicated read-only role for Power BI.
-- Security: DO NOT RUN WITHOUT ADMIN APPROVAL. NEVER hardcode passwords here.
--           Replace <SET_STRONG_PASSWORD_INTERACTIVELY> locally using psql \password
--           after creating the role with NOLOGIN -> LOGIN, or via pgAdmin.
-- ============================================================================

-- Step 1 (as postgres superuser, after explicit approval):
CREATE ROLE commerceiq_bi_ro WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION;

-- Step 2: Set password securely in interactive psql session (never in scripts!):
-- \password commerceiq_bi_ro

-- Step 3: Grant minimal read-only access strictly to dw & analytics schemas
GRANT CONNECT ON DATABASE commerceiq TO commerceiq_bi_ro;
GRANT USAGE ON SCHEMA dw, analytics TO commerceiq_bi_ro;
GRANT SELECT ON ALL TABLES IN SCHEMA dw TO commerceiq_bi_ro;
GRANT SELECT ON ALL TABLES IN SCHEMA analytics TO commerceiq_bi_ro;

-- Ensure future views/tables in analytics remain readable by the BI role
ALTER DEFAULT PRIVILEGES IN SCHEMA analytics
    GRANT SELECT ON TABLES TO commerceiq_bi_ro;

-- Explicitly do NOT grant access to staging (contains free-text review comments & raw dedup geolocation)
REVOKE ALL ON SCHEMA staging FROM commerceiq_bi_ro;
