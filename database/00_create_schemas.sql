-- ============================================================================
-- CommerceIQ — 00_create_schemas.sql
-- Purpose : Create logical PostgreSQL schemas inside database `commerceiq`.
-- Usage   : Connect to `commerceiq` first:
--             psql -h localhost -U postgres -d commerceiq -v ON_ERROR_STOP=1 -f database/00_create_schemas.sql
-- Notes   : Safe and idempotent (IF NOT EXISTS). Does NOT drop or alter unrelated objects.
-- ============================================================================

CREATE SCHEMA IF NOT EXISTS staging;
COMMENT ON SCHEMA staging IS
    'Validated staging tables mirroring the 10 Phase 3 processed CSV datasets prior to dimensional loading.';

CREATE SCHEMA IF NOT EXISTS dw;
COMMENT ON SCHEMA dw IS
    'CommerceIQ analytical data warehouse using a multi-fact constellation schema (6 conformed dimensions, 4 fact tables).';

CREATE SCHEMA IF NOT EXISTS analytics;
COMMENT ON SCHEMA analytics IS
    'Reserved for governed analytical views, reconciled KPI definitions, and Power BI consumption (populated in Phase 6).';
