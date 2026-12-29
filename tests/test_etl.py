"""Automated unit & mocked-transaction tests for CommerceIQ Phase 5 ETL.

Runs safely without requiring a live PostgreSQL password or mutating the warehouse.
"""

from __future__ import annotations

import os
import sys
import unittest
from decimal import Decimal
from pathlib import Path
from unittest.mock import MagicMock, patch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.database.connection import DBConfig, load_db_config
from src.etl.config import (
    DW_EXPECTED_COUNTS,
    FINANCIAL_BENCHMARKS_BRL,
    STAGING_DIR,
    STAGING_LOAD_SPEC,
)
from src.etl.dimension_loader import DIMENSION_SQL_STEPS
from src.etl.extract import (
    compute_csv_financial_totals,
    read_csv_header,
    validate_extract_prerequisites,
)
from src.etl.fact_loader import FACT_SQL_STEPS
from src.etl.logger import ETLLogger, utcnow
from src.etl.pipeline import run_etl_pipeline


class TestETLConfigAndSecurity(unittest.TestCase):
    def test_db_config_safe_summary_hides_secrets(self) -> None:
        cfg = DBConfig(host="127.0.0.1", port=5432, dbname="commerceiq", user="postgres")
        summary = cfg.safe_summary()
        self.assertIn("commerceiq", summary)
        self.assertNotIn("password", summary.lower())

    def test_load_db_config_reads_env_vars(self) -> None:
        with patch.dict(os.environ, {"DB_HOST": "db.local", "DB_PORT": "5433", "DB_NAME": "testdb", "DB_USER": "tester"}):
            cfg = load_db_config(load_dotenv=False)
            self.assertEqual(cfg.host, "db.local")
            self.assertEqual(cfg.port, 5433)
            self.assertEqual(cfg.dbname, "testdb")
            self.assertEqual(cfg.user, "tester")

    def test_expected_mappings_and_counts_match_architecture(self) -> None:
        self.assertEqual(len(STAGING_LOAD_SPEC), 10)
        self.assertEqual(len(DW_EXPECTED_COUNTS), 10)
        self.assertEqual(DW_EXPECTED_COUNTS["dw.dim_date"], 852)
        self.assertEqual(DW_EXPECTED_COUNTS["dw.dim_order_status"], 8)
        self.assertEqual(DW_EXPECTED_COUNTS["dw.fact_orders"], 99441)
        self.assertEqual(DW_EXPECTED_COUNTS["dw.fact_order_items"], 112650)
        self.assertEqual(DW_EXPECTED_COUNTS["dw.fact_payments"], 103886)
        self.assertEqual(DW_EXPECTED_COUNTS["dw.fact_reviews"], 99224)

    def test_dimension_and_fact_loaders_follow_dependency_order(self) -> None:
        dim_targets = [step[0] for step in DIMENSION_SQL_STEPS]
        self.assertLess(dim_targets.index("dw.dim_geography"), dim_targets.index("dw.dim_sellers"))
        self.assertLess(dim_targets.index("dw.dim_geography"), dim_targets.index("dw.dim_customers"))
        self.assertLess(dim_targets.index("dw.dim_date"), dim_targets.index("dw.dim_customers"))

        fact_targets = [step[0] for step in FACT_SQL_STEPS]
        self.assertEqual(fact_targets[0], "dw.fact_orders")
        # Ensure payments and reviews do NOT join dim_products or dim_sellers
        pay_sql = FACT_SQL_STEPS[2][2].lower()
        rev_sql = FACT_SQL_STEPS[3][2].lower()
        self.assertNotIn("dim_products", pay_sql)
        self.assertNotIn("dim_sellers", pay_sql)
        self.assertNotIn("dim_products", rev_sql)
        self.assertNotIn("dim_sellers", rev_sql)
        # Ensure review free-text stays out of dw.fact_reviews
        self.assertNotIn("review_comment_title", rev_sql)
        self.assertNotIn("review_comment_message", rev_sql)

    def test_no_destructive_sql_in_etl_modules(self) -> None:
        etl_dir = PROJECT_ROOT / "src" / "etl"
        for py in etl_dir.glob("*.py"):
            if py.name == "staging_loader.py":
                # staging_loader drops only its own session-local TEMP table (_etl_check_*)
                txt = py.read_text(encoding="utf-8").upper()
                self.assertNotIn("TRUNCATE", txt)
                self.assertNotIn("DROP DATABASE", txt)
                continue
            txt = py.read_text(encoding="utf-8").upper()
            self.assertNotIn("TRUNCATE", txt, f"Unexpected TRUNCATE in {py.name}")
            self.assertNotIn("DROP TABLE", txt, f"Unexpected DROP TABLE in {py.name}")
            self.assertNotIn("DROP DATABASE", txt, f"Unexpected DROP DATABASE in {py.name}")


class TestExtractAndFinancialPrecision(unittest.TestCase):
    def test_manifests_and_mixed_iso8601_review_dates_pass(self) -> None:
        info = validate_extract_prerequisites()
        self.assertEqual(info["raw_files_verified"], 9)
        self.assertEqual(info["processed_files_verified"], 10)
        self.assertEqual(info["review_iso8601_parse_failures"], 0)
        self.assertEqual(len(info["table_headers"]), 10)

    def test_csv_headers_readable_and_non_empty(self) -> None:
        hdr = read_csv_header(STAGING_DIR / "customers_clean.csv")
        self.assertIn("customer_id", hdr)
        self.assertIn("customer_unique_id", hdr)
        self.assertIn("customer_zip_code_prefix", hdr)

    def test_csv_financial_totals_match_exact_decimal_benchmarks(self) -> None:
        totals = compute_csv_financial_totals()
        for metric, expected in FINANCIAL_BENCHMARKS_BRL.items():
            self.assertEqual(totals[metric], expected, f"Decimal mismatch on {metric}")
            self.assertIsInstance(totals[metric], Decimal)

    def test_etl_logger_tracks_durations_without_secrets(self) -> None:
        log = ETLLogger(run_id="test_run")
        t0 = utcnow()
        log.record("staging_load", "copy_orders", "orders_clean.csv", "staging.orders", t0, t0, 99441, 99441, 0, "SUCCESS")
        df = log.to_dataframe()
        self.assertEqual(len(df), 1)
        self.assertEqual(int(df.loc[0, "loaded_rows"]), 99441)
        self.assertIn("total_seconds", log.stage_durations())


class TestPipelineRollbackAndPartialState(unittest.TestCase):
    def test_partial_load_state_aborts_and_rolls_back(self) -> None:
        mock_conn = MagicMock()
        mock_conn.closed = False
        fake_counts = {s["table"]: 0 for s in STAGING_LOAD_SPEC}
        fake_counts.update({k: 0 for k in DW_EXPECTED_COUNTS})
        fake_counts["staging.orders"] = 99441  # simulate partial load!

        with (
            patch("src.etl.pipeline.validate_extract_prerequisites", return_value={"raw_files_verified": 9, "processed_files_verified": 10, "table_headers": {}}),
            patch("src.etl.pipeline.resolve_password", return_value="dummy"),
            patch("src.etl.pipeline.connect_postgres") as mock_connect,
            patch("src.etl.pipeline.acquire_advisory_lock"),
            patch("src.etl.pipeline.release_advisory_lock"),
            patch("src.etl.pipeline.verify_schema_and_tables", return_value={"database": "commerceiq"}),
            patch("src.etl.pipeline.verify_staging_table_headers"),
            patch("src.etl.pipeline.fetch_all_row_counts", return_value=fake_counts),
            patch("src.etl.logger.ETLLogger.write_csv"),
        ):
            mock_connect.return_value.__enter__.return_value = mock_conn
            with self.assertRaises(RuntimeError) as ctx:
                run_etl_pipeline(allow_prompt=False)
            self.assertIn("PARTIAL", str(ctx.exception))
            mock_conn.rollback.assert_called()
            mock_conn.commit.assert_not_called()

    def test_validation_failure_triggers_rollback_not_commit(self) -> None:
        mock_conn = MagicMock()
        mock_conn.closed = False
        empty_counts = {s["table"]: 0 for s in STAGING_LOAD_SPEC}
        empty_counts.update({k: 0 for k in DW_EXPECTED_COUNTS})

        with (
            patch("src.etl.pipeline.validate_extract_prerequisites", return_value={"raw_files_verified": 9, "processed_files_verified": 10, "table_headers": {}}),
            patch("src.etl.pipeline.resolve_password", return_value="dummy"),
            patch("src.etl.pipeline.connect_postgres") as mock_connect,
            patch("src.etl.pipeline.acquire_advisory_lock"),
            patch("src.etl.pipeline.release_advisory_lock"),
            patch("src.etl.pipeline.verify_schema_and_tables", return_value={"database": "commerceiq"}),
            patch("src.etl.pipeline.verify_staging_table_headers"),
            patch("src.etl.pipeline.fetch_all_row_counts", return_value=empty_counts),
            patch("src.etl.pipeline.load_all_staging_tables"),
            patch("src.etl.pipeline.load_all_dimensions"),
            patch("src.etl.pipeline.load_all_facts"),
            patch("src.etl.pipeline.validate_warehouse", return_value={"overall_passed": False, "tests_total": 1, "tests_passed": 0, "tests_failed": 1, "tests": [{"passed": False, "test": "dummy"}]}),
            patch("src.etl.logger.ETLLogger.write_csv"),
        ):
            mock_connect.return_value.__enter__.return_value = mock_conn
            with self.assertRaises(RuntimeError) as ctx:
                run_etl_pipeline(allow_prompt=False)
            self.assertIn("rolled back", str(ctx.exception))
            mock_conn.rollback.assert_called()
            mock_conn.commit.assert_not_called()

    def test_idempotent_noop_commits_nothing_when_equivalent(self) -> None:
        mock_conn = MagicMock()
        mock_conn.closed = False
        full_counts = {s["table"]: s["expected_rows"] for s in STAGING_LOAD_SPEC}
        full_counts.update(DW_EXPECTED_COUNTS)
        equiv_ok = [{"table": s["table"], "equivalent": True} for s in STAGING_LOAD_SPEC]

        with (
            patch("src.etl.pipeline.validate_extract_prerequisites", return_value={"raw_files_verified": 9, "processed_files_verified": 10, "table_headers": {}}),
            patch("src.etl.pipeline.resolve_password", return_value="dummy"),
            patch("src.etl.pipeline.connect_postgres") as mock_connect,
            patch("src.etl.pipeline.acquire_advisory_lock"),
            patch("src.etl.pipeline.release_advisory_lock"),
            patch("src.etl.pipeline.verify_schema_and_tables", return_value={"database": "commerceiq"}),
            patch("src.etl.pipeline.verify_staging_table_headers"),
            patch("src.etl.pipeline.fetch_all_row_counts", return_value=full_counts),
            patch("src.etl.pipeline.verify_staging_exact_equivalence", return_value=equiv_ok),
            patch("src.etl.pipeline.validate_warehouse", return_value={"overall_passed": True, "tests_total": 38, "tests_passed": 38, "tests_failed": 0, "table_row_counts": [], "financial_reconciliation": [], "tests": []}),
            patch("src.etl.pipeline.write_validation_reports"),
            patch("src.etl.logger.ETLLogger.write_csv"),
        ):
            mock_connect.return_value.__enter__.return_value = mock_conn
            res = run_etl_pipeline(allow_prompt=False)
            self.assertEqual(res["mode"], "IDEMPOTENT_NOOP_CHECK")
            mock_conn.commit.assert_not_called()
            mock_conn.rollback.assert_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
