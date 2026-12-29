# ETL Architecture — CommerceIQ (Phase 5)

## 1. End-to-End Flow

```text
data/raw/*.csv (9 files, SHA-256 verified)
data/processed/staging/*.csv (10 files, SHA-256 verified)
            │
            ▼
src/etl/extract.py             (manifest checks, header audit, ISO8601 review-date check, Decimal CSV totals)
            │
            ▼
src/database/connection.py     (Psycopg 3.3.11, getpass/env/pgpass auth, timeout, advisory lock 72491005)
            │
            ▼  [SINGLE TRANSACTION — commits ONLY if ALL 38 checks pass]
src/etl/staging_loader.py      (streaming COPY FROM STDIN -> 10 staging.* tables; zero row-by-row INSERTs)
            │
            ▼
src/etl/dimension_loader.py    (set-based SQL -> dim_date, dim_order_status, dim_geography, dim_products, dim_sellers, dim_customers)
            │
            ▼
src/etl/fact_loader.py         (set-based SQL -> fact_orders, fact_order_items, fact_payments, fact_reviews)
            │
            ▼
src/etl/validators.py          (row counts, 3-way NUMERIC financial recon, PK/FK/business rules, CTE fan-out check)
            │
            ▼
reports/phase_5/               (ETL_EXECUTION_LOG.csv, TABLE_ROW_COUNTS.csv, FINANCIAL_RECONCILIATION.csv, VALIDATION_RESULTS.json)
```

## 2. Key Engineering Guarantees

- **Zero Server Filesystem Dependency:** `COPY FROM STDIN` streams CSV bytes from Python directly into PostgreSQL.
- **No Destructive Operations:** Zero `TRUNCATE`, `DROP TABLE`, or `DELETE` on production tables.
- **Single-Transaction Atomicity:** Initial load of all 10 staging + 6 dimension + 4 fact tables + validation runs inside one PostgreSQL transaction; any error rolls back completely.
- **Content-Verified Idempotency (Not Just Row Counts):** On repeat runs, each staging CSV is streamed into a session-local `TEMP TABLE` and compared bidirectionally with `EXCEPT ALL` against the loaded `staging.*` table. Even a single cell change or extra duplicate in `staging.geolocation` fails equivalence loudly. Clean equivalence returns a no-op (`rollback` — zero writes).
- **Concurrency Safety:** Session-level PostgreSQL advisory lock (`pg_try_advisory_lock(72491005)`) prevents overlapping loads.
- **Security:** Interactive `getpass` prompt (once per run) or libpq `pgpass.conf` / local env vars; passwords are never logged, hardcoded, or committed.

## 3. Dependency Order & Grain Integrity

1. `staging.*` (10 tables, explicit column lists)
2. Independent dimensions: `dw.dim_date` (`852`), `dw.dim_order_status` (`8`), `dw.dim_geography` (`19,177`), `dw.dim_products` (`32,951`)
3. Dependent dimensions: `dw.dim_sellers` (`3,095`), `dw.dim_customers` (`96,096` — deterministic `ROW_NUMBER()` tie-broken by `order_purchase_timestamp DESC, order_id DESC`)
4. Parent fact: `dw.fact_orders` (`99,441` — preserves historical order-time geography!)
5. Child facts: `dw.fact_order_items` (`112,650`), `dw.fact_payments` (`103,886`, no product/seller FK), `dw.fact_reviews` (`99,224`, composite PK, free-text excluded)
