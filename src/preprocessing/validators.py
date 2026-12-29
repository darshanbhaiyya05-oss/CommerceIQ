"""Automated Phase 3 validation checks (data, key, Decimal financial, relationship & derived fields)."""

from __future__ import annotations

from typing import Any

import pandas as pd

from .common import (
    cents_to_brl_str,
    check_key_uniqueness,
    detect_encoding,
    sha256_file,
    sum_cents_series,
)
from .config import (
    COMPLETE_MONTH_END,
    COMPLETE_MONTH_START,
    EXPECTED_RAW_FILES,
    RAW_DIR,
    RAW_MANIFEST_PATH,
    STAGING_DIR,
    STAGING_FILES,
)

# Phase 2 empirical validation reference benchmarks (used strictly as assertions, never hardcoded outputs)
PHASE2_BENCHMARK_DELIVERED_GMV_CENTS = 1322149811       # R$13,221,498.11
PHASE2_BENCHMARK_DELIVERED_FREIGHT_CENTS = 219827564    # R$2,198,275.64
PHASE2_BENCHMARK_DELIVERED_GROSS_CENTS = 1541977375     # R$15,419,773.75


def load_raw_for_validation() -> dict[str, pd.DataFrame]:
    raw: dict[str, pd.DataFrame] = {}
    for key, fname in EXPECTED_RAW_FILES.items():
        path = RAW_DIR / fname
        raw[key] = pd.read_csv(path, encoding=detect_encoding(path), low_memory=False)
    return raw


def load_staging_from_disk() -> dict[str, pd.DataFrame]:
    """Reload all 10 staging CSV files preserving exact string/zip/nullable/datetime types."""
    zip_dtype = {
        "customer_zip_code_prefix": "string",
        "seller_zip_code_prefix": "string",
        "geolocation_zip_code_prefix": "string",
        "zip_code_prefix": "string",
    }
    id_cols = {
        "order_id": "string",
        "customer_id": "string",
        "customer_unique_id": "string",
        "product_id": "string",
        "seller_id": "string",
        "review_id": "string",
    }
    date_map = {
        "orders": [
            "order_purchase_timestamp",
            "order_approved_at",
            "order_delivered_carrier_date",
            "order_delivered_customer_date",
            "order_estimated_delivery_date",
        ],
        "order_items": ["shipping_limit_date"],
        "reviews": ["review_creation_date", "review_answer_timestamp"],
    }
    staged: dict[str, pd.DataFrame] = {}
    for key, fname in STAGING_FILES.items():
        path = STAGING_DIR / fname
        dtype = {**zip_dtype, **id_cols}
        staged[key] = pd.read_csv(
            path,
            dtype=dtype,
            parse_dates=date_map.get(key, []),
            low_memory=False,
            keep_default_na=True,
        )
    return staged


def validate_raw_immutability() -> dict[str, Any]:
    base = pd.read_csv(RAW_MANIFEST_PATH, dtype={"file_name": str, "sha256_checksum": str})
    checks = []
    all_ok = True
    for _, row in base.iterrows():
        path = RAW_DIR / row["file_name"]
        exists = path.exists()
        cur_sha = sha256_file(path) if exists else ""
        matched = exists and (cur_sha == row["sha256_checksum"])
        if not matched:
            all_ok = False
        checks.append({"file_name": row["file_name"], "exists": exists, "sha256_matched": matched})
    return {"passed": all_ok, "files_checked": len(checks), "details": checks}


def run_all_validations(
    raw: dict[str, pd.DataFrame] | None = None,
    staged: dict[str, pd.DataFrame] | None = None,
) -> dict[str, Any]:
    if raw is None:
        raw = load_raw_for_validation()
    if staged is None:
        staged = load_staging_from_disk()

    tests: list[dict[str, Any]] = []

    def record(category: str, name: str, passed: bool, detail: str) -> None:
        tests.append({"category": category, "test": name, "passed": bool(passed), "detail": detail})

    # 1. Raw immutability
    raw_check = validate_raw_immutability()
    record(
        "data_integrity",
        "raw_files_sha256_unchanged",
        raw_check["passed"],
        f"{raw_check['files_checked']}/9 raw files match baseline SHA-256",
    )

    # 2. Row-count reconciliation
    exact_row_keys = ["orders", "customers", "order_items", "payments", "reviews", "products", "sellers"]
    for k in exact_row_keys:
        ok = len(staged[k]) == len(raw[k])
        record(
            "data_integrity",
            f"row_count_preserved_{k}",
            ok,
            f"raw={len(raw[k])}, staged={len(staged[k])}",
        )

    # Geolocation exact dedup reconciliation
    raw_geo_dupes = int(raw["geolocation"].duplicated().sum())
    expected_geo = len(raw["geolocation"]) - raw_geo_dupes
    record(
        "data_integrity",
        "geolocation_exact_dedup_reconciled",
        len(staged["geolocation"]) == expected_geo,
        f"raw={len(raw['geolocation'])}, removed_exact_dupes={raw_geo_dupes}, staged={len(staged['geolocation'])}",
    )

    # Translation rows = official + 2 manual + 1 unknown
    record(
        "data_integrity",
        "translation_row_count_reconciled",
        len(staged["translation"]) == len(raw["translation"]) + 3,
        f"official={len(raw['translation'])}, expected={len(raw['translation'])+3}, staged={len(staged['translation'])}",
    )

    # 3. Identifier & key uniqueness checks
    pk_map = {
        "orders": ["order_id"],
        "customers": ["customer_id"],
        "order_items": ["order_id", "order_item_id"],
        "payments": ["order_id", "payment_sequential"],
        "reviews": ["review_id", "order_id"],
        "products": ["product_id"],
        "sellers": ["seller_id"],
        "translation": ["product_category_name"],
        "geography_lookup": ["zip_code_prefix"],
    }
    for tbl, cols in pk_map.items():
        ok, dupes, nulls = check_key_uniqueness(staged[tbl], cols)
        record(
            "identifier_quality",
            f"pk_unique_{tbl}",
            ok,
            f"key={cols}, duplicate_rows={dupes}, null_rows={nulls}",
        )

    # customer_unique_id cardinality check
    cust_uniq = int(staged["customers"]["customer_unique_id"].nunique())
    cust_ids = int(staged["customers"]["customer_id"].nunique())
    record(
        "identifier_quality",
        "customer_unique_id_lt_customer_id",
        cust_uniq == 96096 and cust_uniq < cust_ids,
        f"customer_unique_id={cust_uniq}, customer_id={cust_ids}",
    )

    # 5-character zero-padded zip checks (reloaded from CSV!)
    for tbl, col in [
        ("customers", "customer_zip_code_prefix"),
        ("sellers", "seller_zip_code_prefix"),
        ("geolocation", "geolocation_zip_code_prefix"),
        ("geography_lookup", "zip_code_prefix"),
    ]:
        s = staged[tbl][col].dropna().astype(str)
        all_len5 = bool((s.str.len() == 5).all() and s.str.isdigit().all())
        lead_zero = int(s.str.startswith("0").sum())
        record(
            "identifier_quality",
            f"zip_5char_zero_padded_{tbl}",
            all_len5 and lead_zero > 0,
            f"all_5_digit_strings={all_len5}, leading_zero_rows={lead_zero}",
        )

    # 4. Exact Decimal/Centavo Financial Integrity Checks
    raw_merch_c = sum_cents_series(raw["order_items"]["price"])
    stg_merch_c = sum_cents_series(staged["order_items"]["price"])
    record(
        "financial_integrity",
        "all_orders_merch_exact_cents",
        raw_merch_c == stg_merch_c,
        f"raw=R${cents_to_brl_str(raw_merch_c)}, staged=R${cents_to_brl_str(stg_merch_c)}, diff_cents={stg_merch_c - raw_merch_c}",
    )

    raw_frt_c = sum_cents_series(raw["order_items"]["freight_value"])
    stg_frt_c = sum_cents_series(staged["order_items"]["freight_value"])
    record(
        "financial_integrity",
        "all_orders_freight_exact_cents",
        raw_frt_c == stg_frt_c,
        f"raw=R${cents_to_brl_str(raw_frt_c)}, staged=R${cents_to_brl_str(stg_frt_c)}, diff_cents={stg_frt_c - raw_frt_c}",
    )

    raw_pay_c = sum_cents_series(raw["payments"]["payment_value"])
    stg_pay_c = sum_cents_series(staged["payments"]["payment_value"])
    record(
        "financial_integrity",
        "all_orders_payment_exact_cents",
        raw_pay_c == stg_pay_c,
        f"raw=R${cents_to_brl_str(raw_pay_c)}, staged=R${cents_to_brl_str(stg_pay_c)}, diff_cents={stg_pay_c - raw_pay_c}",
    )

    # Delivered-only totals (recalculated from raw & staged independently)
    raw_deliv_ids = set(raw["orders"].loc[raw["orders"]["order_status"] == "delivered", "order_id"])
    stg_deliv_ids = set(staged["orders"].loc[staged["orders"]["is_delivered"].astype(bool), "order_id"])
    raw_d_items = raw["order_items"][raw["order_items"]["order_id"].isin(raw_deliv_ids)]
    stg_d_items = staged["order_items"][staged["order_items"]["order_id"].isin(stg_deliv_ids)]

    raw_dgmv_c = sum_cents_series(raw_d_items["price"])
    stg_dgmv_c = sum_cents_series(stg_d_items["price"])
    raw_dfrt_c = sum_cents_series(raw_d_items["freight_value"])
    stg_dfrt_c = sum_cents_series(stg_d_items["freight_value"])
    stg_dgross_c = stg_dgmv_c + stg_dfrt_c

    raw_dpay_c = sum_cents_series(raw["payments"][raw["payments"]["order_id"].isin(raw_deliv_ids)]["payment_value"])
    stg_dpay_c = sum_cents_series(staged["payments"][staged["payments"]["order_id"].isin(stg_deliv_ids)]["payment_value"])

    record(
        "financial_integrity",
        "delivered_gmv_matches_raw_and_benchmark",
        stg_dgmv_c == raw_dgmv_c == PHASE2_BENCHMARK_DELIVERED_GMV_CENTS,
        f"raw=R${cents_to_brl_str(raw_dgmv_c)}, staged=R${cents_to_brl_str(stg_dgmv_c)}, benchmark=R${cents_to_brl_str(PHASE2_BENCHMARK_DELIVERED_GMV_CENTS)}",
    )
    record(
        "financial_integrity",
        "delivered_freight_matches_raw_and_benchmark",
        stg_dfrt_c == raw_dfrt_c == PHASE2_BENCHMARK_DELIVERED_FREIGHT_CENTS,
        f"raw=R${cents_to_brl_str(raw_dfrt_c)}, staged=R${cents_to_brl_str(stg_dfrt_c)}, benchmark=R${cents_to_brl_str(PHASE2_BENCHMARK_DELIVERED_FREIGHT_CENTS)}",
    )
    record(
        "financial_integrity",
        "delivered_gross_matches_benchmark",
        stg_dgross_c == PHASE2_BENCHMARK_DELIVERED_GROSS_CENTS,
        f"staged=R${cents_to_brl_str(stg_dgross_c)}, benchmark=R${cents_to_brl_str(PHASE2_BENCHMARK_DELIVERED_GROSS_CENTS)}",
    )
    record(
        "financial_integrity",
        "delivered_payments_match_raw_exact_cents",
        stg_dpay_c == raw_dpay_c,
        f"raw=R${cents_to_brl_str(raw_dpay_c)}, staged=R${cents_to_brl_str(stg_dpay_c)}",
    )

    # 5. Relationship Integrity Checks
    ord_ids = set(staged["orders"]["order_id"])
    cust_id_set = set(staged["customers"]["customer_id"])
    prod_ids = set(staged["products"]["product_id"])
    sell_ids = set(staged["sellers"]["seller_id"])
    lookup_zips = set(staged["geography_lookup"]["zip_code_prefix"])
    cat_keys = set(staged["translation"]["product_category_name"])

    fk_checks = [
        ("fk_orders_customers", set(staged["orders"]["customer_id"]) - cust_id_set),
        ("fk_items_orders", set(staged["order_items"]["order_id"]) - ord_ids),
        ("fk_items_products", set(staged["order_items"]["product_id"]) - prod_ids),
        ("fk_items_sellers", set(staged["order_items"]["seller_id"]) - sell_ids),
        ("fk_payments_orders", set(staged["payments"]["order_id"]) - ord_ids),
        ("fk_reviews_orders", set(staged["reviews"]["order_id"]) - ord_ids),
        ("fk_products_translation", set(staged["products"]["product_category_name"]) - cat_keys),
        ("fk_customers_geo_lookup", set(staged["customers"]["customer_zip_code_prefix"]) - lookup_zips),
        ("fk_sellers_geo_lookup", set(staged["sellers"]["seller_zip_code_prefix"]) - lookup_zips),
    ]
    for name, orphans in fk_checks:
        record("relationship_integrity", name, len(orphans) == 0, f"orphan_keys={len(orphans)}")

    # Valid unmatched orders preserved (775 no items, 1 no payment, 768 no reviews)
    no_items = len(ord_ids - set(staged["order_items"]["order_id"]))
    no_pay = len(ord_ids - set(staged["payments"]["order_id"]))
    no_rev = len(ord_ids - set(staged["reviews"]["order_id"]))
    record(
        "relationship_integrity",
        "valid_unmatched_orders_preserved",
        no_items == 775 and no_pay == 1 and no_rev == 768,
        f"no_items={no_items}, no_payments={no_pay}, no_reviews={no_rev}",
    )

    # Anti-fan-out check: joining order_items to products, sellers, translation, and geography_lookup preserves exact GMV
    enriched_items = (
        staged["order_items"][["order_id", "order_item_id", "product_id", "seller_id", "price"]]
        .merge(staged["products"][["product_id", "product_category_name_english"]], on="product_id", how="left")
        .merge(staged["sellers"][["seller_id", "seller_zip_code_prefix"]], on="seller_id", how="left")
        .merge(staged["geography_lookup"][["zip_code_prefix", "macro_region"]], left_on="seller_zip_code_prefix", right_on="zip_code_prefix", how="left")
    )
    enr_c = sum_cents_series(enriched_items["price"])
    record(
        "relationship_integrity",
        "dimension_joins_zero_fanout",
        len(enriched_items) == len(staged["order_items"]) and enr_c == stg_merch_c,
        f"rows={len(enriched_items)}/{len(staged['order_items'])}, diff_cents={enr_c - stg_merch_c}",
    )

    # 6. Derived Field Validation
    ords = staged["orders"]
    # Late delivery must be NA for all ineligible orders
    inelig = ~ords["is_eligible_for_delivery_kpi"].astype(bool)
    inelig_na_ok = bool(ords.loc[inelig, "is_late_delivery"].isna().all())
    record(
        "derived_fields",
        "ineligible_orders_have_null_sla",
        inelig_na_ok,
        f"ineligible_orders={int(inelig.sum())}, all_null_is_late_delivery={inelig_na_ok}",
    )

    # Date-only late delivery matches exact recomputation
    elig = ords[ords["is_eligible_for_delivery_kpi"].astype(bool)]
    recomp_late = int((elig["order_delivered_customer_date"].dt.normalize() > elig["order_estimated_delivery_date"].dt.normalize()).sum())
    stored_late = int(elig["is_late_delivery"].sum())
    record(
        "derived_fields",
        "date_only_sla_logic_verified",
        recomp_late == stored_late == 6534,
        f"stored_late={stored_late}, recomputed_late={recomp_late}, eligible={len(elig)}",
    )

    # Complete reporting month strictly 2017-02..2018-08
    ym = ords["purchase_year_month"].astype(str)
    exp_comp = (ym >= COMPLETE_MONTH_START) & (ym <= COMPLETE_MONTH_END)
    act_comp = ords["is_complete_reporting_month"].astype(bool)
    record(
        "derived_fields",
        "complete_month_flag_verified",
        bool((exp_comp == act_comp).all()),
        f"complete_month_orders={int(act_comp.sum())}, incomplete_orders={int((~act_comp).sum())}",
    )

    # YoY comparable months strictly Feb..Aug inside complete window
    exp_yoy = exp_comp & ords["order_purchase_timestamp"].dt.month.isin({2, 3, 4, 5, 6, 7, 8})
    act_yoy = ords["is_yoy_comparable_month"].astype(bool)
    record(
        "derived_fields",
        "yoy_comparable_flag_verified",
        bool((exp_yoy == act_yoy).all()),
        f"yoy_comparable_orders={int(act_yoy.sum())}",
    )

    # No unknown/unmapped category left NULL in products_clean
    prod_null_en = int(staged["products"]["product_category_name_english"].isna().sum())
    record(
        "derived_fields",
        "products_all_have_english_label",
        prod_null_en == 0,
        f"null_english_labels={prod_null_en}",
    )

    passed_count = sum(1 for t in tests if t["passed"])
    failed_count = len(tests) - passed_count

    return {
        "overall_passed": failed_count == 0,
        "tests_total": len(tests),
        "tests_passed": passed_count,
        "tests_failed": failed_count,
        "financial_reconciliation_brl": {
            "all_orders_merch_raw": cents_to_brl_str(raw_merch_c),
            "all_orders_merch_staged": cents_to_brl_str(stg_merch_c),
            "all_orders_freight_raw": cents_to_brl_str(raw_frt_c),
            "all_orders_freight_staged": cents_to_brl_str(stg_frt_c),
            "all_orders_payment_raw": cents_to_brl_str(raw_pay_c),
            "all_orders_payment_staged": cents_to_brl_str(stg_pay_c),
            "delivered_gmv_raw": cents_to_brl_str(raw_dgmv_c),
            "delivered_gmv_staged": cents_to_brl_str(stg_dgmv_c),
            "delivered_freight_raw": cents_to_brl_str(raw_dfrt_c),
            "delivered_freight_staged": cents_to_brl_str(stg_dfrt_c),
            "delivered_gross_staged": cents_to_brl_str(stg_dgross_c),
            "delivered_payment_raw": cents_to_brl_str(raw_dpay_c),
            "delivered_payment_staged": cents_to_brl_str(stg_dpay_c),
        },
        "tests": tests,
    }
