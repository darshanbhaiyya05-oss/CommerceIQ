"""Unit and integration tests for CommerceIQ Phase 3 preprocessing logic."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.preprocessing.cleaners import (
    clean_category_translation,
    clean_orders,
    clean_payments,
    clean_products,
)
from src.preprocessing.common import (
    TransformationLogger,
    check_key_uniqueness,
    deterministic_mode,
    normalize_city_name,
    standardize_zip_series,
    sum_cents_series,
    to_cents_decimal,
)
from src.preprocessing.config import PROCESSED_MANIFEST_PATH
from src.preprocessing.validators import run_all_validations


class TestCommonHelpers(unittest.TestCase):
    def test_standardize_zip_preserves_leading_zeros(self) -> None:
        zips, valid = standardize_zip_series(pd.Series(["1037", "01037", 456, "123456", "ABC", None]))
        self.assertEqual(zips.iloc[0], "01037")
        self.assertEqual(zips.iloc[1], "01037")
        self.assertEqual(zips.iloc[2], "00456")
        self.assertTrue(bool(valid.iloc[0]))
        self.assertFalse(bool(valid.iloc[3]))
        self.assertFalse(bool(valid.iloc[4]))
        self.assertFalse(bool(valid.iloc[5]))

    def test_normalize_city_name_accents_and_spacing(self) -> None:
        self.assertEqual(normalize_city_name("  São   Paulo "), "sao paulo")
        self.assertEqual(normalize_city_name("Açailândia"), "acailandia")
        self.assertEqual(normalize_city_name("Moji-Mirim / SP"), "moji mirim sp")
        self.assertTrue(pd.isna(normalize_city_name(None)))

    def test_decimal_cent_arithmetic_avoids_float_drift(self) -> None:
        # 0.1 + 0.2 in float != 0.3, exact cents must equal 30
        self.assertEqual(sum_cents_series(pd.Series([0.1, 0.2])), 30)
        self.assertEqual(to_cents_decimal("13221498.11"), 1322149811)

    def test_deterministic_mode_breaks_ties_alphabetically(self) -> None:
        self.assertEqual(deterministic_mode(pd.Series(["rj", "sp", "sp", "rj"])), "rj")

    def test_key_uniqueness_checker(self) -> None:
        df = pd.DataFrame({"a": [1, 2, 2], "b": ["x", "y", "z"]})
        ok, dupes, nulls = check_key_uniqueness(df, ["a"])
        self.assertFalse(ok)
        self.assertEqual(dupes, 2)
        self.assertEqual(nulls, 0)
        ok_comp, dupes_comp, nulls_comp = check_key_uniqueness(df, ["a", "b"])
        self.assertTrue(ok_comp)
        self.assertEqual(dupes_comp, 0)
        self.assertEqual(nulls_comp, 0)


class TestCleanerRules(unittest.TestCase):
    def test_orders_calendar_date_sla_vs_exact_ts_and_null_ineligible(self) -> None:
        sample = pd.DataFrame({
            "order_id": ["o1", "o2", "o3"],
            "customer_id": ["c1", "c2", "c3"],
            "order_status": ["delivered", "delivered", "canceled"],
            "order_purchase_timestamp": ["2018-05-01 10:00:00", "2018-05-01 10:00:00", "2018-05-01 10:00:00"],
            "order_approved_at": ["2018-05-01 11:00:00", "2018-05-01 11:00:00", None],
            "order_delivered_carrier_date": ["2018-05-02 10:00:00", "2018-05-02 10:00:00", None],
            # o1 delivered same calendar day (15:00) as estimated midnight -> ON TIME (date-only), LATE (exact-ts)!
            # o2 delivered next calendar day -> LATE under both!
            "order_delivered_customer_date": ["2018-05-10 15:00:00", "2018-05-11 08:00:00", None],
            "order_estimated_delivery_date": ["2018-05-10 00:00:00", "2018-05-10 00:00:00", "2018-05-10 00:00:00"],
        })
        out = clean_orders(sample, TransformationLogger()).set_index("order_id")
        self.assertFalse(bool(out.loc["o1", "is_late_delivery"]))
        self.assertTrue(bool(out.loc["o1", "is_late_delivery_exact_ts"]))
        self.assertTrue(bool(out.loc["o2", "is_late_delivery"]))
        self.assertTrue(pd.isna(out.loc["o3", "is_late_delivery"]))

    def test_products_preserves_invalid_weight_and_maps_categories(self) -> None:
        trans = clean_category_translation(
            pd.DataFrame({"product_category_name": ["beleza_saude"], "product_category_name_english": ["health_beauty"]}),
            TransformationLogger(),
        )
        prods = pd.DataFrame({
            "product_id": ["p1", "p2", "p3"],
            "product_category_name": ["beleza_saude", "pc_gamer", None],
            "product_name_lenght": [10.0, 20.0, None],
            "product_description_lenght": [50.0, 60.0, None],
            "product_photos_qty": [1.0, 2.0, None],
            "product_weight_g": [0.0, 100.0, None],
            "product_length_cm": [10.0, 10.0, 10.0],
            "product_height_cm": [5.0, 5.0, 5.0],
            "product_width_cm": [5.0, 5.0, 5.0],
        })
        out = clean_products(prods, trans, TransformationLogger()).set_index("product_id")
        self.assertIn("product_name_length", out.columns)
        self.assertEqual(out.loc["p1", "product_weight_g"], 0.0)  # preserved, NOT wiped
        self.assertTrue(bool(out.loc["p1", "is_invalid_weight"]))
        self.assertEqual(out.loc["p2", "translation_source"], "manual")
        self.assertEqual(out.loc["p3", "product_category_name_english"], "Unknown")
        self.assertTrue(bool(out.loc["p3", "is_category_missing_raw"]))

    def test_payments_preserves_zero_and_split_rows(self) -> None:
        pays = pd.DataFrame({
            "order_id": ["o1", "o1", "o2"],
            "payment_sequential": [1, 2, 1],
            "payment_type": ["credit_card", "voucher", "not_defined"],
            "payment_installments": [3, 1, 0],
            "payment_value": [100.0, 0.0, 0.0],
        })
        out = clean_payments(pays, TransformationLogger())
        self.assertEqual(len(out), 3)
        self.assertEqual(int(out["is_split_payment_order"].sum()), 2)
        self.assertEqual(int(out["is_zero_payment"].sum()), 2)
        self.assertEqual(int(out["is_zero_installments"].sum()), 1)
        self.assertEqual(int(out["is_undefined_payment_type"].sum()), 1)


class TestProcessedDatasetIntegration(unittest.TestCase):
    def test_full_validation_suite_passes(self) -> None:
        self.assertTrue(PROCESSED_MANIFEST_PATH.exists(), "Run scripts/run_preprocessing.py before tests.")
        res = run_all_validations()
        failed = [t for t in res["tests"] if not t["passed"]]
        self.assertTrue(res["overall_passed"], f"Failed validation checks: {failed}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
