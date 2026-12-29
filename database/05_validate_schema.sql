-- ============================================================================
-- CommerceIQ — 05_validate_schema.sql
-- Purpose : Read-only PostgreSQL catalog verification for schemas, tables,
--           primary keys, foreign keys, CHECK constraints, indexes, and
--           empty-table assertions (Phase 4).
-- ============================================================================

-- 1. Verify required schemas exist
SELECT schema_name
FROM information_schema.schemata
WHERE schema_name IN ('staging', 'dw', 'analytics')
ORDER BY schema_name;

-- 2. Verify all 20 expected tables (10 staging + 6 dw dims + 4 dw facts)
SELECT table_schema, table_name, table_type
FROM information_schema.tables
WHERE table_schema IN ('staging', 'dw', 'analytics')
ORDER BY table_schema, table_name;

-- 3. Verify primary keys & unique constraints
SELECT
    tc.table_schema,
    tc.table_name,
    tc.constraint_type,
    tc.constraint_name,
    STRING_AGG(kcu.column_name, ', ' ORDER BY kcu.ordinal_position) AS key_columns
FROM information_schema.table_constraints tc
JOIN information_schema.key_column_usage kcu
  ON tc.constraint_name = kcu.constraint_name
 AND tc.table_schema = kcu.table_schema
WHERE tc.table_schema IN ('staging', 'dw')
  AND tc.constraint_type IN ('PRIMARY KEY', 'UNIQUE')
GROUP BY tc.table_schema, tc.table_name, tc.constraint_type, tc.constraint_name
ORDER BY tc.table_schema, tc.table_name, tc.constraint_type;

-- 4. Verify foreign keys in `dw`
SELECT
    tc.table_name AS source_table,
    kcu.column_name AS fk_column,
    ccu.table_name AS referenced_table,
    ccu.column_name AS referenced_column,
    tc.constraint_name
FROM information_schema.table_constraints tc
JOIN information_schema.key_column_usage kcu
  ON tc.constraint_name = kcu.constraint_name
 AND tc.table_schema = kcu.table_schema
JOIN information_schema.constraint_column_usage ccu
  ON ccu.constraint_name = tc.constraint_name
 AND ccu.table_schema = tc.table_schema
WHERE tc.table_schema = 'dw'
  AND tc.constraint_type = 'FOREIGN KEY'
ORDER BY tc.table_name, kcu.column_name;

-- 5. Verify CHECK constraints in `dw`
SELECT
    conrelid::regclass AS table_name,
    conname AS check_name,
    pg_get_constraintdef(oid) AS definition
FROM pg_constraint
WHERE contype = 'c'
  AND connamespace = 'dw'::regnamespace
ORDER BY conrelid::regclass::text, conname;

-- 6. Verify custom indexes
SELECT schemaname, tablename, indexname
FROM pg_indexes
WHERE schemaname IN ('staging', 'dw')
  AND indexname LIKE 'idx_%'
ORDER BY schemaname, tablename, indexname;

-- 7. Verify all Phase 4 tables are EMPTY (no real data loaded yet)
SELECT 'staging.orders' AS tbl, COUNT(*) AS row_count FROM staging.orders
UNION ALL SELECT 'staging.customers', COUNT(*) FROM staging.customers
UNION ALL SELECT 'staging.order_items', COUNT(*) FROM staging.order_items
UNION ALL SELECT 'staging.payments', COUNT(*) FROM staging.payments
UNION ALL SELECT 'staging.reviews', COUNT(*) FROM staging.reviews
UNION ALL SELECT 'staging.products', COUNT(*) FROM staging.products
UNION ALL SELECT 'staging.sellers', COUNT(*) FROM staging.sellers
UNION ALL SELECT 'staging.category_translation', COUNT(*) FROM staging.category_translation
UNION ALL SELECT 'staging.geolocation', COUNT(*) FROM staging.geolocation
UNION ALL SELECT 'staging.geography_lookup', COUNT(*) FROM staging.geography_lookup
UNION ALL SELECT 'dw.dim_date', COUNT(*) FROM dw.dim_date
UNION ALL SELECT 'dw.dim_order_status', COUNT(*) FROM dw.dim_order_status
UNION ALL SELECT 'dw.dim_geography', COUNT(*) FROM dw.dim_geography
UNION ALL SELECT 'dw.dim_customers', COUNT(*) FROM dw.dim_customers
UNION ALL SELECT 'dw.dim_products', COUNT(*) FROM dw.dim_products
UNION ALL SELECT 'dw.dim_sellers', COUNT(*) FROM dw.dim_sellers
UNION ALL SELECT 'dw.fact_orders', COUNT(*) FROM dw.fact_orders
UNION ALL SELECT 'dw.fact_order_items', COUNT(*) FROM dw.fact_order_items
UNION ALL SELECT 'dw.fact_payments', COUNT(*) FROM dw.fact_payments
UNION ALL SELECT 'dw.fact_reviews', COUNT(*) FROM dw.fact_reviews
ORDER BY tbl;
