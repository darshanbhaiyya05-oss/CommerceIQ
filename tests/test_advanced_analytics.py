"""Static SQL, safety, methodology & statistical-helper tests for Phase 7."""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

ADV_DIR = PROJECT_ROOT / "database" / "analytics" / "advanced"
EXPECTED_SQL = [
    "01_customer_profile.sql",
    "02_customer_segmentation.sql",
    "03_repeat_purchase.sql",
    "04_cohort_retention.sql",
    "05_category_growth.sql",
    "06_product_concentration.sql",
    "07_regional_diagnostics.sql",
    "08_seller_scorecard.sql",
    "09_delivery_satisfaction.sql",
    "10_validate_advanced_analytics.sql",
]


class TestPhase7AdvancedSQL(unittest.TestCase):
    def test_all_10_advanced_sql_scripts_exist(self) -> None:
        for name in EXPECTED_SQL:
            self.assertTrue((ADV_DIR / name).exists(), f"Missing {name}")

    def test_no_destructive_or_dml_sql(self) -> None:
        for name in EXPECTED_SQL:
            txt = re.sub(r"--.*$", "", (ADV_DIR / name).read_text(encoding="utf-8"), flags=re.M).upper()
            for pat in [r"\bDROP\s+", r"\bTRUNCATE\b", r"\bDELETE\s+FROM\b", r"\bINSERT\s+INTO\b", r"\bUPDATE\s+\w+\s+SET\b", r"\bCASCADE\b"]:
                self.assertIsNone(re.search(pat, txt), f"Forbidden {pat} in {name}")

    def test_balanced_parens_all_scripts(self) -> None:
        for name in EXPECTED_SQL:
            txt = re.sub(r"--.*$", "", (ADV_DIR / name).read_text(encoding="utf-8"), flags=re.M)
            self.assertEqual(txt.count("("), txt.count(")"), f"Unbalanced parens in {name}")

    def test_recency_uses_fixed_historical_date_not_current_date(self) -> None:
        raw = (ADV_DIR / "01_customer_profile.sql").read_text(encoding="utf-8")
        txt = re.sub(r"--.*$", "", raw, flags=re.M).upper()
        self.assertIn("2018-10-18", txt)
        self.assertNotIn("CURRENT_DATE", txt)
        self.assertNotIn("NOW()", txt)

    def test_no_churn_labels_in_segmentation(self) -> None:
        txt = (ADV_DIR / "02_customer_segmentation.sql").read_text(encoding="utf-8").lower()
        self.assertNotIn("'churn", txt)

    def test_cohort_excludes_future_cells_beyond_2018_08(self) -> None:
        txt = (ADV_DIR / "04_cohort_retention.sql").read_text(encoding="utf-8")
        self.assertIn("<= DATE '2018-08-01'", txt)

    def test_seller_scorecard_uses_single_seller_subset_for_sla(self) -> None:
        txt = (ADV_DIR / "08_seller_scorecard.sql").read_text(encoding="utf-8").upper()
        self.assertIn("HAVING COUNT(DISTINCT I.SELLER_ID) = 1", txt)

    def test_statistical_helper_computes_effect_size_and_ci(self) -> None:
        from scripts.run_advanced_analytics import compute_delivery_review_stats
        rng = np.random.default_rng(0)
        n = 100
        df = pd.DataFrame({
            "order_id": [f"o{i}" for i in range(n)],
            "customer_unique_id": [f"c{i}" for i in range(n)],
            "is_late_delivery": [False] * 60 + [True] * 40,
            "delay_calendar_days": list(rng.integers(-15, 0, 60)) + list(rng.integers(1, 20, 40)),
            "order_avg_review_score": list(rng.choice([4, 5], 60)) + list(rng.choice([1, 2], 40)),
            "has_shared_review_id": [False] * n,
            "is_multi_review_order": [False] * n,
        })
        res = compute_delivery_review_stats(df)
        p = res["primary_order_weighted"]
        self.assertGreater(p["mean_diff_ontime_minus_late"], 1.5)
        self.assertGreater(p["rank_biserial_effect_size_r"], 0.5)
        self.assertLess(p["spearman_rho_delay_vs_score"], -0.5)
        self.assertEqual(len(p["bootstrap_95ci_mean_diff"]), 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
