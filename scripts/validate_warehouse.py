"""Standalone read-only validator for the populated CommerceIQ PostgreSQL warehouse.

Usage (PowerShell):
    .venv\\Scripts\\python.exe scripts\\validate_warehouse.py
"""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from src.database.connection import connect_postgres, load_db_config, resolve_password
from src.etl.config import FINANCIAL_RECON_PATH, TABLE_COUNTS_PATH, VALIDATION_JSON_PATH
from src.etl.validators import validate_warehouse, verify_schema_and_tables, write_validation_reports


def main() -> int:
    cfg = load_db_config()
    try:
        password = resolve_password(cfg, allow_prompt=True)
        with connect_postgres(cfg, password=password, autocommit=True) as conn:
            schema_info = verify_schema_and_tables(conn)
            results = validate_warehouse(conn)
    except Exception as exc:
        print(f"[ERROR] Warehouse validation failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1

    write_validation_reports(results, TABLE_COUNTS_PATH, FINANCIAL_RECON_PATH, VALIDATION_JSON_PATH)
    print(f"Database       : {schema_info['database']} ({schema_info['table_count']} tables verified)")
    print(f"overall_passed : {results['overall_passed']}")
    print(f"tests_passed   : {results['tests_passed']}/{results['tests_total']} (failed={results['tests_failed']})")
    for t in results["tests"]:
        mark = "PASS" if t["passed"] else "FAIL"
        print(f"  [{mark}] {t['category']} :: {t['test']} -> {t['detail']}")
    print("\nFan-out CTE check:", results["fanout_cte_check"])
    return 0 if results["overall_passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
