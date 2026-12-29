"""Transaction-managed, advisory-locked, content-verified idempotent ETL pipeline orchestrator."""

from __future__ import annotations

from typing import Any

from src.database.connection import (
    DBConfig,
    acquire_advisory_lock,
    connect_postgres,
    load_db_config,
    release_advisory_lock,
    resolve_password,
)

from .config import (
    ETL_LOG_PATH,
    FINANCIAL_RECON_PATH,
    TABLE_COUNTS_PATH,
    VALIDATION_JSON_PATH,
)
from .dimension_loader import load_all_dimensions
from .extract import validate_extract_prerequisites
from .fact_loader import load_all_facts
from .logger import ETLLogger, utcnow
from .staging_loader import (
    load_all_staging_tables,
    verify_staging_exact_equivalence,
    verify_staging_table_headers,
)
from .validators import (
    fetch_all_row_counts,
    validate_warehouse,
    verify_schema_and_tables,
    write_validation_reports,
)


def run_etl_pipeline(config: DBConfig | None = None, allow_prompt: bool = True) -> dict[str, Any]:
    """Execute full CommerceIQ Phase 5 ETL pipeline with strict transaction safety.

    Behavior:
    - If ALL 20 tables are empty -> executes initial bulk COPY + dimension + fact load
      + full post-load validation inside a SINGLE transaction, committing only if all checks pass.
    - If ALL 20 tables are populated -> verifies exact multiset content equivalence via
      TEMP tables + EXCEPT ALL (zero destructive ops!) and runs full warehouse validation;
      returns a clean NO-OP if equivalent, or aborts loudly on any mismatch/partial load.
    """
    logger = ETLLogger()
    cfg = config or load_db_config()

    # Step 1: Pre-execution manifest & ISO8601 extract checks (before opening DB connection)
    t_pre = utcnow()
    extract_info = validate_extract_prerequisites()
    logger.record(
        stage="precheck",
        task_name="verify_manifests_and_extract_schema",
        source="docs/*MANIFEST.csv + data/processed/staging/*",
        target="local_memory",
        start_time=t_pre,
        end_time=utcnow(),
        extracted_rows=10,
        loaded_rows=0,
        rejected_rows=0,
        status="SUCCESS",
    )
    print(
        f"[1/6] Manifests verified: {extract_info['raw_files_verified']} raw, "
        f"{extract_info['processed_files_verified']} processed CSVs intact."
    )

    # Step 2: Secure DB auth (prompts once via getpass if needed)
    password = resolve_password(cfg, allow_prompt=allow_prompt)
    print(f"[2/6] Connecting to {cfg.safe_summary()} ...")

    with connect_postgres(cfg, password=password, autocommit=False) as conn:
        acquire_advisory_lock(conn)
        try:
            # Verify database identity, schemas, 20 tables & exact staging column headers
            schema_info = verify_schema_and_tables(conn)
            verify_staging_table_headers(conn, extract_info["table_headers"])
            existing_counts = fetch_all_row_counts(conn)
            non_empty = {k: v for k, v in existing_counts.items() if v > 0}

            if len(non_empty) == 0:
                mode = "INITIAL_LOAD"
                print("[3/6] All 20 tables empty -> starting transactional INITIAL LOAD ...")

                load_all_staging_tables(conn, logger)
                print("[4/6] Staging bulk COPY complete (10 tables). Populating dimensions & facts ...")

                load_all_dimensions(conn, logger)
                load_all_facts(conn, logger)
                print("[5/6] Dimensions (6) & Facts (4) populated. Running post-load validation ...")

                t_val = utcnow()
                validation = validate_warehouse(conn)
                logger.record(
                    stage="validation",
                    task_name="post_load_warehouse_validation",
                    source="commerceiq.staging + dw",
                    target="validation_suite",
                    start_time=t_val,
                    end_time=utcnow(),
                    extracted_rows=validation["tests_total"],
                    loaded_rows=validation["tests_passed"],
                    rejected_rows=validation["tests_failed"],
                    status="SUCCESS" if validation["overall_passed"] else "FAILED",
                )
                if not validation["overall_passed"]:
                    failed = [t for t in validation["tests"] if not t["passed"]]
                    conn.rollback()
                    raise RuntimeError(f"Post-load validation FAILED; transaction rolled back. Failures: {failed}")

                conn.commit()
                print(
                    f"[6/6] COMMITTED! Validation passed: "
                    f"{validation['tests_passed']}/{validation['tests_total']} checks."
                )

            elif len(non_empty) == len(existing_counts):
                mode = "IDEMPOTENT_NOOP_CHECK"
                print("[3/6] All 20 tables already populated -> verifying exact content equivalence ...")

                equiv_results = verify_staging_exact_equivalence(conn, logger)
                mismatches = [r for r in equiv_results if not r["equivalent"]]
                if mismatches:
                    conn.rollback()
                    raise RuntimeError(
                        f"Existing database content DIFFERS from staging CSVs! "
                        f"No changes made. Mismatches: {mismatches}"
                    )

                t_val = utcnow()
                validation = validate_warehouse(conn)
                logger.record(
                    stage="validation",
                    task_name="idempotent_warehouse_validation",
                    source="commerceiq.staging + dw",
                    target="validation_suite",
                    start_time=t_val,
                    end_time=utcnow(),
                    extracted_rows=validation["tests_total"],
                    loaded_rows=validation["tests_passed"],
                    rejected_rows=validation["tests_failed"],
                    status="SUCCESS" if validation["overall_passed"] else "FAILED",
                )
                conn.rollback()  # No writes committed during NO-OP verification
                if not validation["overall_passed"]:
                    failed = [t for t in validation["tests"] if not t["passed"]]
                    raise RuntimeError(f"Existing warehouse validation FAILED: {failed}")

                print(
                    f"[4/6] IDEMPOTENT NO-OP VERIFIED: 10/10 staging tables match exact CSV multisets; "
                    f"warehouse checks {validation['tests_passed']}/{validation['tests_total']} passed."
                )

            else:
                mode = "PARTIAL_STATE_ABORT"
                conn.rollback()
                raise RuntimeError(
                    f"Database is in an inconsistent PARTIAL load state "
                    f"({len(non_empty)}/{len(existing_counts)} tables non-empty). "
                    f"Aborting with zero changes. Non-empty tables: {non_empty}"
                )

            write_validation_reports(validation, TABLE_COUNTS_PATH, FINANCIAL_RECON_PATH, VALIDATION_JSON_PATH)
            logger.write_csv(ETL_LOG_PATH)

            return {
                "run_id": logger.run_id,
                "mode": mode,
                "schema_info": schema_info,
                "durations": logger.stage_durations(),
                "validation": validation,
            }

        except Exception:
            if not conn.closed:
                conn.rollback()
            logger.write_csv(ETL_LOG_PATH)
            raise
        finally:
            release_advisory_lock(conn)
