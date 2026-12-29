"""Single-command entry point for CommerceIQ Phase 5 ETL pipeline.

Usage (PowerShell):
    .venv\\Scripts\\python.exe scripts\\run_etl.py

Prompts securely for your PostgreSQL password ONCE via getpass (unless
DB_PASSWORD / PGPASSWORD / pgpass.conf is already configured locally).
"""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from src.etl.config import (
    ETL_LOG_PATH,
    FINANCIAL_RECON_PATH,
    TABLE_COUNTS_PATH,
    VALIDATION_JSON_PATH,
)
from src.etl.pipeline import run_etl_pipeline


def main() -> int:
    try:
        result = run_etl_pipeline(allow_prompt=True)
    except Exception as exc:
        print(f"\n[ERROR] ETL failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        print(f"Failure log saved to: {ETL_LOG_PATH}", file=sys.stderr)
        return 1

    print("\n=== ETL EXECUTION SUMMARY ===")
    print(f"Run ID          : {result['run_id']}")
    print(f"Execution Mode  : {result['mode']}")
    print(f"Database        : {result['schema_info']['database']}")
    print(f"Stage Durations : {result['durations']}")
    val = result["validation"]
    print(f"Validation      : {val['tests_passed']}/{val['tests_total']} passed (failed={val['tests_failed']})")
    print(f"Reports written : {ETL_LOG_PATH}")
    print(f"                  {TABLE_COUNTS_PATH}")
    print(f"                  {FINANCIAL_RECON_PATH}")
    print(f"                  {VALIDATION_JSON_PATH}")
    return 0 if val["overall_passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
