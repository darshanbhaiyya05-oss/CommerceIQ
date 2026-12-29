# ETL Execution Guide — CommerceIQ (Phase 5)

## Prerequisites

- PostgreSQL `18.6` running on `127.0.0.1:5432` with empty `commerceiq` database and Phase 4 scripts `00`–`04` applied.
- Python `.venv` configured with `requirements.txt` (includes `psycopg[binary]==3.3.11`).
- Validated raw files in `data/raw/` and staging CSVs in `data/processed/staging/`.

## Single-Command Execution (Initial Load & Idempotent Re-Run)

From PowerShell in `<PROJECT_ROOT>`:

```powershell
# Run #1 — Initial Load (prompts securely for your PostgreSQL password once)
.\.venv\Scripts\python.exe scripts\run_etl.py

# Run #2 — Idempotent No-Op Verification (proves exact multiset equivalence, zero duplicates!)
.\.venv\Scripts\python.exe scripts\run_etl.py
```

### Standalone Read-Only Warehouse Validation

```powershell
.\.venv\Scripts\python.exe scripts\validate_warehouse.py
```

## Optional Non-Sensitive Configuration

Copy `.env.example` to `.env` (gitignored) to override `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, or `DB_CONNECT_TIMEOUT`. Leave `DB_PASSWORD` unset to enter your password securely via `getpass` (or configure `%APPDATA%\postgresql\pgpass.conf`).

## Generated Phase 5 Reports

- `reports/phase_5/ETL_EXECUTION_LOG.csv` — run ID, UTC start/end timestamps, durations, row counts, status.
- `reports/phase_5/TABLE_ROW_COUNTS.csv` — expected vs. actual counts for all 20 tables.
- `reports/phase_5/FINANCIAL_RECONCILIATION.csv` — 3-way exact `NUMERIC` CSV ↔ staging ↔ `dw` ↔ benchmark reconciliation.
- `reports/phase_5/VALIDATION_RESULTS.json` — all 38 validation assertions and CTE fan-out check output.

## Troubleshooting

- **`fe_sendauth` / non-interactive error:** Run directly in your local PowerShell terminal (not a piped stdin session) so `getpass` can prompt interactively.
- **Partial load state error:** The pipeline aborts cleanly without altering existing rows. Inspect `TABLE_ROW_COUNTS.csv` and decide explicitly before approving any refresh.
- **Advisory lock error:** Ensure no other `run_etl.py` process is currently executing.
