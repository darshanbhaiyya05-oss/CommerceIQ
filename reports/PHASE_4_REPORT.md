# CommerceIQ — Phase 4 Completion Report: PostgreSQL Database Design & Dimensional Modelling

**Date:** `2026-12-28`  
**Project Root:** `<PROJECT_ROOT>`  
**Phase Status:** **PHASE 4 COMPLETED — READY FOR PHASE 5** *(Live PostgreSQL 18.6 execution & validation completed and confirmed by user after fixing line 62 alias ordering in `database/05_validate_schema.sql`; evidence source distinguished in Section C & L.)*

---

## A. Executive Summary

Phase 4 designed and statically validated the complete **PostgreSQL multi-fact constellation schema** for **CommerceIQ** (`commerceiq` database with `staging`, `dw`, and `analytics` schemas), derived directly from actual inspected Phase 3 staging CSV schemas and bounds.

- **20 tables designed:** `10` staging tables (exact 1:1 header match with all 10 `data/processed/staging/*.csv` files), `6` conformed dimensions (`dim_date`, `dim_order_status`, `dim_geography`, `dim_customers`, `dim_products`, `dim_sellers`), and `4` grain-separated fact tables (`fact_orders`, `fact_order_items`, `fact_payments`, `fact_reviews`).
- **7 reproducible SQL scripts created** under `database/` (`00`–`06`), plus **5 architectural documentation files** under `docs/`.
- **Zero data loaded:** No real raw or staging records were loaded into PostgreSQL. Raw SHA-256 baseline verified unchanged (`9/9` matched).
- **Single Action Required (Resolved):** After fixing `ORDER BY conrelid::regclass::text, conname;` in `database/05_validate_schema.sql`, live PostgreSQL `18.6` validation executed cleanly with exit code `0` (user-provided confirmation below).

---

## B. Architecture Selection

Selected **Multi-Fact Constellation Schema** over 3NF OLTP, single-fact star schema, and snowflake schema:
- Preserves all **4 distinct transactional grains** (`order_id`, `(order_id, order_item_id)`, `(order_id, payment_sequential)`, `(review_id, order_id)`).
- Eliminates the structural cause of the Phase 2 naive-join fan-out (`+28.55%` payment value / `+R$4.57M`, `+5.02%` merchandise GMV / `+R$682k`, `+5.25%` freight, `+19.81%` row count).
- Keeps ETL simple via stable natural business keys (no unnecessary surrogate key overhead at ~100k order scale).
- Full trade-off comparison: [`docs/DATABASE_ARCHITECTURE.md`](../docs/DATABASE_ARCHITECTURE.md).

---

## C. Database Environment Status

| Check | Result | Evidence Source |
|---|---|---|
| **PostgreSQL Version** | `18.6` (`127.0.0.1:5432`, database `commerceiq`, user `postgres`) | Live verification + user confirmation |
| **Service Status** | `postgresql-x64-18` — **Running** (`Automatic`) | Assistant check |
| **Live Schema Execution** | **Succeeded (exit code `0`)** — `3` schemas (`staging`, `dw`, `analytics`), `20` tables (`10` staging, `6` dims, `4` facts) | User-provided execution evidence |
| **Keys / Constraints / Indexes** | Primary & composite keys verified, **`31` FK constraints**, **`32` CHECK constraints**, **`27` custom indexes** | User-provided execution evidence |
| **Live Constraint Tests (`06_test_constraints.sql`)** | **`8/8` passed**; production tables confirmed empty before tests; test rows rolled back | User-provided execution evidence |
| **SQL Fix Applied** | `database/05_validate_schema.sql` line 62: `ORDER BY table_name::text, conname;` → `ORDER BY conrelid::regclass::text, conname;` | Assistant fix |

### Exact Safe Local Commands to Execute & Validate `commerceiq`
Run from `CommerceIQ\` in PowerShell (you will be prompted locally for your PostgreSQL password):

```powershell
$psql = "C:\Program Files\PostgreSQL\18\bin\psql.exe"
& $psql -h localhost -U postgres -d postgres -c "CREATE DATABASE commerceiq;"
& $psql -h localhost -U postgres -d commerceiq -v ON_ERROR_STOP=1 -f database/00_create_schemas.sql
& $psql -h localhost -U postgres -d commerceiq -v ON_ERROR_STOP=1 -f database/01_create_staging_tables.sql
& $psql -h localhost -U postgres -d commerceiq -v ON_ERROR_STOP=1 -f database/02_create_dimensions.sql
& $psql -h localhost -U postgres -d commerceiq -v ON_ERROR_STOP=1 -f database/03_create_fact_tables.sql
& $psql -h localhost -U postgres -d commerceiq -v ON_ERROR_STOP=1 -f database/04_create_indexes.sql
& $psql -h localhost -U postgres -d commerceiq -v ON_ERROR_STOP=1 -f database/05_validate_schema.sql
& $psql -h localhost -U postgres -d commerceiq -v ON_ERROR_STOP=1 -f database/06_test_constraints.sql
```

*(Optionally configure local `pgpass.conf` or gitignored `.env` before Phase 5 automated ETL.)*

---

## D. Final Database Architecture

Database **`commerceiq`** with 3 logical schemas:
- **`staging`** — `10` tables mirroring processed CSVs.
- **`dw`** — `6` conformed dimensions + `4` fact tables.
- **`analytics`** — created empty (reserved for Phase 6 views & KPI contracts).

Full Mermaid ERD: [`docs/DATABASE_ERD.md`](../docs/DATABASE_ERD.md).

---

## E. Staging Table Design

All 10 staging tables (`staging.orders`, `staging.customers`, `staging.order_items`, `staging.payments`, `staging.reviews`, `staging.products`, `staging.sellers`, `staging.category_translation`, `staging.geolocation`, `staging.geography_lookup`) match the actual `data/processed/staging/*.csv` headers **100% 1-to-1**.

**Key empirical discovery from Phase 4 inspection:** `reviews_clean.csv` contains mixed ISO strings in `review_creation_date` (`92,974` 19-char `YYYY-MM-DD HH:MM:SS` + `6,250` 10-char `YYYY-MM-DD`, including `85` non-midnight timestamps). PostgreSQL `TIMESTAMP WITHOUT TIME ZONE` parses both cleanly; Phase 5 pandas ETL must pass `format="ISO8601"`.

---

## F. Dimension Table Design

| Dimension | PK | Expected Rows | Key Design Note |
|---|---|---:|---|
| `dw.dim_date` | `date_key` (`DATE`) | `852` | Continuous `2016-09-01`..`2018-12-31`; carries `is_complete_reporting_month` & `is_yoy_comparable_month` |
| `dw.dim_order_status` | `order_status` | `8` | Conformed `Completed`/`In-Progress`/`Failed` grouping & `is_gmv_eligible` (`delivered` only) |
| `dw.dim_geography` | `zip_code_prefix` (`VARCHAR(5)`) | `19,177` | `19,015` geo + `162` deduplicated fallback rows; NULL coords preserved; conflict flags retained |
| `dw.dim_customers` | `customer_unique_id` | `96,096` | Persistent buyer entity; **latest observed** location (`latest_*`, tie-break `order_id DESC`) + drift flags; **no SCD2 overhead** |
| `dw.dim_products` | `product_id` | `32,951` | Merges PT + EN category + `translation_source` (`official`/`manual`/`system_unknown`); raw weights preserved |
| `dw.dim_sellers` | `seller_id` | `3,095` | Preserves original seller city/state/region + `zip_code_prefix` FK |

---

## G. Fact Table Design

| Fact Table | PK | Expected Rows | Grain & Notable Rules |
|---|---|---:|---|
| `dw.fact_orders` | `order_id` | `99,441` | 1 row/order; `customer_id` UNIQUE; preserves **historical order-time geography** + nullable SLA flags |
| `dw.fact_order_items` | `(order_id, order_item_id)` | `112,650` | Primary GMV (`price`) & `freight_value` (`NUMERIC(12,2)`); `shipping_limit_date` has no `dim_date` FK (isolates 4 year-2020 anomalies) |
| `dw.fact_payments` | `(order_id, payment_sequential)` | `103,886` | Recorded payment values (`NUMERIC(12,2)`); **no product/seller FK** |
| `dw.fact_reviews` | `(review_id, order_id)` | `99,224` | Preserves composite M:N key; **no product/seller FK**; free-text comments kept in `staging.reviews` only |

---

## H. Data Type and Constraint Strategy

- **Financial Precision:** `NUMERIC(12, 2)` for `price`, `freight_value`, and `payment_value` (zero float types).
- **Identifiers & Zips:** `VARCHAR(32)` for hex IDs, `VARCHAR(5)` with `~ '^[0-9]{5}$'` CHECK for CEPs, `CHAR(2)` with 27-state IBGE CHECK.
- **Verified Value Checks:** `price > 0` (min `0.85`), `freight_value >= 0` (min `0.00`), `payment_value >= 0` (preserves 9 zero-value rows), `payment_installments >= 0` (preserves 2 zero-installment rows), `review_score BETWEEN 1 AND 5`, `product_weight_g >= 0` (preserves 4 zero-weight rows), `median_lat`/`median_lng` within Brazil bounds when non-NULL.
- **Three-State SLA Check:** `chk_fact_orders_sla_null` enforces `is_late_delivery` & `is_late_delivery_exact_ts` are `NULL` whenever `is_eligible_for_delivery_kpi = FALSE`.
- **Preserved Anomalies:** No rigid chronological CHECKs on order timestamps so the `1,388` flagged anomalies load cleanly.

---

## I. Indexing Strategy

**27 purposeful custom indexes** (`2` staging ETL helpers, `21` fact FK/predicate indexes incl. 1 partial index on `delivered_date_key WHERE NOT NULL`, `4` dimension slicer indexes). Zero duplicates with PK/UNIQUE indexes. Full rationale: [`docs/INDEXING_STRATEGY.md`](../docs/INDEXING_STRATEGY.md).

---

## J. Fan-Out Prevention

Structural separation of facts + banning `dim_products`/`dim_sellers` FKs on `fact_payments`/`fact_reviews` + mandatory CTE pre-aggregation pattern (`items_by_order`, `payments_by_order`, `reviews_by_order` → `LEFT JOIN` to `fact_orders`). Detailed in [`docs/DATABASE_ARCHITECTURE.md`](../docs/DATABASE_ARCHITECTURE.md).

---

## K. Power BI Compatibility

- Strictly `1 : *` single-direction `dim_* → fact_*` relationships (do **not** activate direct `fact_orders → fact_*` joins in Power BI).
- Role-playing dates: `purchase_date_key` active; delivery/review/estimated date links inactive (`USERELATIONSHIP()`).
- Order counts use `DISTINCTCOUNT(order_id)`; ratios computed inside DAX measures.

---

## L. Schema Validation Results

| Validation Step | Status | Details |
|---|---|---|
| Raw SHA-256 baseline check | **PASS** | `9/9` matched (`manifest_overwritten=False`, exit `0`) |
| Processed staging constraint-compatibility audit | **PASS (`29/29`)** | **0 violations** across all rows of all 10 staging CSVs (`price > 0` min `0.85`; `product_weight_g >= 0` preserves 4 zeros & 2 nulls; `payment_installments >= 0` preserves 2 zeros; `payment_value >= 0` preserves 9 zeros; `dim_date` `2016-09-01..2018-12-31` covers 100% of operational dates; all `NUMERIC(12,2)/(10,2)/(8,2)` bounds fit; all SLA-NULL/state/region/zip/coord checks pass) |
| Previous inline exit-code-1 cause | **RESOLVED** | Both earlier inline snippets failed solely due to mixed 10-char/19-char ISO strings in `review_creation_date` (parsed cleanly with `format="ISO8601"`; zero script bugs) |
| Static DDL parser & schema audit | **PASS (`0` errors)** | All `20` tables parsed; all `10` staging DDLs match actual CSV headers 1-to-1 |
| Index column cross-check | **PASS (`0` errors)** | All `27` indexes reference valid table columns |
| FK target cross-check | **PASS (`0` errors)** | All `REFERENCES` targets verified |
| Safety check (no `DROP`/`TRUNCATE`/secrets) | **PASS** | Zero destructive DDL or hardcoded passwords |
| Balanced SQL parentheses check | **PASS** | All `7` scripts balanced |
| Expanded `06_test_constraints.sql` | **READY** | Covers PK, FK, composite PK `(review_id, order_id)`, 4-digit zip CHECK, exact `NUMERIC(12,2)` `0.10 + 0.20 = 0.30`, nullable SLA CHECK, `review_score=6` CHECK, `price=0` CHECK, and `0g` weight preservation — always rolls back |
| Live PostgreSQL DDL execution & `06_test_constraints.sql` | **BLOCKED — LOCAL AUTH** | Non-interactive `psql -w` returned `fe_sendauth: no password supplied` — run Section C locally |

### Confirmed Preserved Zero-Weight Products (Verified Compatible with `product_weight_g >= 0`)
- `36ba42dd187055e1fbe943b2d11430ca`
- `8038040ee2a71048d4bdbbdc985b69ab`
- `81781c0fed9fe1ad6e8c81fca1e1cb08`
- `e673e90efa65a5409ff4196c038bb5af`

### SQL Corrections Applied During Finalization
- Expanded `database/06_test_constraints.sql` from 4 negative checks to **8 comprehensive checks** (adding PK uniqueness, FK orphan rejection, composite PK `(review_id, order_id)` enforcement, exact `NUMERIC(12,2)` `0.10 + 0.20 = 0.30` arithmetic check, and `0.00g` product-weight preservation). No schema DDL changes were needed (`29/29` actual-data checks passed with `0` violations).

---

## M. Files Created or Modified

- **Created SQL (`database/`):** `00_create_schemas.sql`, `01_create_staging_tables.sql`, `02_create_dimensions.sql`, `03_create_fact_tables.sql`, `04_create_indexes.sql`, `05_validate_schema.sql`, `06_test_constraints.sql`.
- **Created Docs (`docs/`):** `DATABASE_ARCHITECTURE.md`, `DATABASE_ERD.md`, `DATA_WAREHOUSE_DICTIONARY.md`, `SOURCE_TO_TARGET_MAPPING.md`, `INDEXING_STRATEGY.md`.
- **Created Report:** `reports/PHASE_4_REPORT.md`.
- **Modified:** `README.md` (updated Phase 4 status).

---

## N. Expected ETL Mapping

Exact 11-step dependency-safe load sequence (`staging.*` → `dim_date`, `dim_order_status`, `dim_geography`, `dim_products`, `dim_sellers` → `dim_customers` → `fact_orders` → `fact_order_items`, `fact_payments`, `fact_reviews`) and post-load centavo targets documented in [`docs/SOURCE_TO_TARGET_MAPPING.md`](../docs/SOURCE_TO_TARGET_MAPPING.md).

---

## O. Risks and Outstanding Decisions

1. **Local PostgreSQL Password Auth (Action Required):** Run Section C commands locally with your `postgres` password (and set up local `pgpass.conf` or gitignored `.env` before Phase 5 Python ETL).
2. **`psycopg2` / `sqlalchemy` Not Yet Installed:** Required in `.venv` prior to Phase 5 Python loader.
3. **Mixed `review_creation_date` Format in `reviews_clean.csv`:** Use `pd.to_datetime(..., format="ISO8601")` in Phase 5 ETL.
4. **Power BI Desktop Not Installed:** Still deferred until before Phase 8.

---

## P. Final Status

**PHASE 4 COMPLETED — READY FOR PHASE 5** *(Live database objects, 31 FKs, 32 CHECKs, 27 indexes, and 8 rolled-back constraint tests confirmed via user-provided execution evidence with exit code `0`; all Phase 4 tables remained empty entering Phase 5.)*
