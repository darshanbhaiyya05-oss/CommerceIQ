"""Static SQL safety, schema-qualification, column cross-reference & runner tests for Phase 6."""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

ANALYTICS_DIR = PROJECT_ROOT / "database" / "analytics"
EXPECTED_SCRIPTS = [
    "01_order_summary.sql",
    "02_executive_kpis.sql",
    "03_sales_growth.sql",
    "04_product_category.sql",
    "05_regional_analytics.sql",
    "06_payment_analytics.sql",
    "07_seller_delivery.sql",
    "08_review_analytics.sql",
    "09_financial_reconciliation.sql",
    "10_validate_analytics.sql",
]


class TestAnalyticsSQLStaticAudit(unittest.TestCase):
    def test_all_10_sql_scripts_exist(self) -> None:
        for name in EXPECTED_SCRIPTS:
            self.assertTrue((ANALYTICS_DIR / name).exists(), f"Missing {name}")

    def test_no_destructive_or_dml_statements(self) -> None:
        for name in EXPECTED_SCRIPTS:
            raw = (ANALYTICS_DIR / name).read_text(encoding="utf-8")
            no_comments = re.sub(r"--.*$", "", raw, flags=re.M).upper()
            for bad in [r"\bDROP\s+TABLE\b", r"\bDROP\s+VIEW\b", r"\bCASCADE\b", r"\bTRUNCATE\b", r"\bDELETE\s+FROM\b", r"\bINSERT\s+INTO\b", r"\bUPDATE\s+\w+\s+SET\b"]:
                self.assertIsNone(re.search(bad, no_comments), f"Forbidden pattern {bad} in {name}")

    def test_balanced_parentheses_all_scripts(self) -> None:
        for name in EXPECTED_SCRIPTS:
            txt = re.sub(r"--.*$", "", (ANALYTICS_DIR / name).read_text(encoding="utf-8"), flags=re.M)
            self.assertEqual(txt.count("("), txt.count(")"), f"Unbalanced parens in {name}")

    def test_order_summary_uses_separate_ctes_no_direct_child_fact_join(self) -> None:
        txt = (ANALYTICS_DIR / "01_order_summary.sql").read_text(encoding="utf-8").lower()
        self.assertIn("items_by_order as", txt)
        self.assertIn("payments_by_order as", txt)
        self.assertIn("reviews_by_order as", txt)
        # Ensure child facts are never joined directly to each other
        self.assertNotIn("join dw.fact_payments", txt)
        self.assertNotIn("join dw.fact_reviews", txt)
        self.assertNotIn("join dw.fact_order_items", txt)

    def test_yoy_uses_exact_12_month_date_shift_not_blind_lag12(self) -> None:
        txt = (ANALYTICS_DIR / "03_sales_growth.sql").read_text(encoding="utf-8").lower()
        self.assertIn("interval '12 months'", txt)
        self.assertNotIn("lag(c.delivered_gmv_brl, 12)", txt)

    def test_all_views_schema_qualified_under_analytics(self) -> None:
        for name in EXPECTED_SCRIPTS[:9]:
            txt = (ANALYTICS_DIR / name).read_text(encoding="utf-8")
            views = re.findall(r"CREATE\s+OR\s+REPLACE\s+VIEW\s+([\w.]+)", txt, re.I)
            self.assertGreaterEqual(len(views), 1, f"No view found in {name}")
            for v in views:
                self.assertTrue(v.startswith("analytics.v_"), f"View {v} in {name} must start with analytics.v_")

    def test_regional_analytics_uses_order_time_geography_not_latest(self) -> None:
        txt = (ANALYTICS_DIR / "05_regional_analytics.sql").read_text(encoding="utf-8").lower()
        self.assertIn("order_macro_region", txt)
        self.assertIn("order_state", txt)
        self.assertNotIn("latest_state", txt)
        self.assertNotIn("latest_macro_region", txt)

    def test_run_analytics_deploy_order_matches_dependencies(self) -> None:
        import scripts.run_analytics as ra
        self.assertEqual(ra.DEPLOY_SCRIPTS[0], "01_order_summary.sql")
        self.assertEqual(len(ra.DEPLOY_SCRIPTS), 9)
        self.assertIn("total_orders", ra.BENCHMARK_EXACT)
        self.assertIn("delivered_merchandise_gmv_brl", ra.BENCHMARK_EXACT)


if __name__ == "__main__":
    unittest.main(verbosity=2)
