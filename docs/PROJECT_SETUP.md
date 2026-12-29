# CommerceIQ — Local Setup & Reproduction Guide

Reproduce the complete end-to-end platform — from raw Olist CSV verification through PostgreSQL warehouse loading, analytical SQL deployment, statistical analysis, and Power BI dashboard setup.

---

## 1. Prerequisites
- **Python:** `3.13.x` (tested on `3.13.7`)
- **PostgreSQL:** `18.x` (tested on `18.6`, listening on `127.0.0.1:5432`)
- **Power BI Desktop:** Latest Microsoft Store or official download (<https://learn.microsoft.com/power-bi/fundamentals/desktop-get-the-desktop>)
- **Git** (optional, for cloning/version control)

---

## 2. Clone & Python Environment Setup
```powershell
git clone <YOUR_REPO_URL>
cd CommerceIQ

python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## 3. Acquire Official Raw Dataset (Excluded from Git)
1. Download the **Brazilian E-Commerce Public Dataset by Olist** from <https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce> (or use Kaggle CLI: `kaggle datasets download -d olistbr/brazilian-ecommerce -p data/raw --unzip`).
2. Extract all **9 CSV files** directly into `data/raw/` without renaming or modifying any file.
3. Verify SHA-256 checksums, encodings, headers, and row counts:
   ```powershell
   .\.venv\Scripts\python.exe scripts\verify_raw_data.py
   ```

## 4. Run Preprocessing & Data Quality Validation (Phase 3)
```powershell
.\.venv\Scripts\python.exe scripts\run_preprocessing.py
.\.venv\Scripts\python.exe scripts\validate_processed_data.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
Outputs 10 clean staging CSVs under `data/processed/staging/` (excluded from Git) and verifies `47/47` data quality checks.

## 5. Create PostgreSQL Database & Schema (Phase 4)
Configure non-sensitive defaults (copy `.env.example` → `.env` if desired; **never** commit `.env` or hardcode passwords):
```text
DB_HOST=127.0.0.1
DB_PORT=5432
DB_NAME=commerceiq
DB_USER=postgres
```
Create an empty `commerceiq` database and execute DDL scripts in order via `psql`:
```powershell
$psql = "C:\Program Files\PostgreSQL\18\bin\psql.exe"
& $psql -h 127.0.0.1 -p 5432 -U postgres -c "CREATE DATABASE commerceiq;"
foreach ($f in @("00_create_schemas.sql","01_create_staging_tables.sql","02_create_dimensions.sql","03_create_fact_tables.sql","04_create_indexes.sql","05_validate_schema.sql","06_test_constraints.sql")) {
    & $psql -h 127.0.0.1 -p 5432 -U postgres -d commerceiq -v ON_ERROR_STOP=1 -f "database\$f"
}
```

## 6. Run ETL Pipeline & Warehouse Validation (Phase 5)
Each script securely prompts once for your PostgreSQL password via `getpass`:
```powershell
.\.venv\Scripts\python.exe scripts\run_etl.py
.\.venv\Scripts\python.exe scripts\validate_warehouse.py
```
Re-running `run_etl.py` executes `IDEMPOTENT_NOOP_CHECK` without duplicating records.

## 7. Deploy SQL Analytics, Advanced Views & BI Views (Phases 6–8)
```powershell
.\.venv\Scripts\python.exe scripts\run_analytics.py
.\.venv\Scripts\python.exe scripts\run_advanced_analytics.py
& "C:\Program Files\PostgreSQL\18\bin\psql.exe" -h 127.0.0.1 -p 5432 -U postgres -d commerceiq -v ON_ERROR_STOP=1 -f "database\powerbi\02_create_bi_views.sql"
```
*(Optional: create a dedicated read-only Power BI role using [`database/powerbi/01_create_readonly_role.sql`](../database/powerbi/01_create_readonly_role.sql) and set its password interactively via `\password commerceiq_bi_ro`.)*

## 8. Connect & Refresh Power BI Desktop
1. Follow [`powerbi/DASHBOARD_BUILD_GUIDE.md`](../powerbi/DASHBOARD_BUILD_GUIDE.md) and [`powerbi/POWER_QUERY.md`](../powerbi/POWER_QUERY.md) (server `127.0.0.1:5432`, database `commerceiq`, Import mode).
2. Import [`powerbi/commerceiq_theme.json`](../powerbi/commerceiq_theme.json) and bulk-load all **51 DAX measures** via [`powerbi/CommerceIQ_Measures.tmdl`](../powerbi/CommerceIQ_Measures.tmdl) ([`TMDL_IMPORT_GUIDE.md`](../powerbi/TMDL_IMPORT_GUIDE.md)).
3. Run [`powerbi/DAX_VALIDATION_QUERIES.dax`](../powerbi/DAX_VALIDATION_QUERIES.dax) in **DAX Query View** to verify live parity with PostgreSQL.
