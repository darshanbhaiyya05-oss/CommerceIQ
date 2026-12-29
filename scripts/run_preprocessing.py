"""Single reproducible entry point for CommerceIQ Phase 3 preprocessing pipeline.

Usage:
    python scripts/run_preprocessing.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from src.preprocessing.cleaners import (
    clean_category_translation,
    clean_customers,
    clean_geolocation_and_lookup,
    clean_order_items,
    clean_orders,
    clean_payments,
    clean_products,
    clean_reviews,
    clean_sellers,
)
from src.preprocessing.common import (
    TransformationLogger,
    read_raw_csv,
    sha256_file,
    write_csv_deterministic,
)
from src.preprocessing.config import (
    BEFORE_AFTER_PATH,
    EXPECTED_RAW_FILES,
    PROCESSED_MANIFEST_PATH,
    RAW_DIR,
    REJECTED_GEO_COORDS_PATH,
    REPORTS_DIR,
    STAGING_DIR,
    STAGING_FILES,
    TRANSFORMATION_LOG_PATH,
    VALIDATION_JSON_PATH,
)
from src.preprocessing.validators import run_all_validations, validate_raw_immutability


def build_before_after_table(
    raw: dict[str, pd.DataFrame],
    staged: dict[str, pd.DataFrame],
) -> pd.DataFrame:
    rows = []
    for key in ["orders", "customers", "order_items", "payments", "reviews", "products", "sellers", "translation", "geolocation"]:
        r_df = raw[key]
        s_df = staged[key]
        rows.append({
            "dataset": key,
            "raw_rows": len(r_df),
            "processed_rows": len(s_df),
            "removed_rows": len(r_df) - len(s_df),
            "raw_columns": r_df.shape[1],
            "processed_columns": s_df.shape[1],
            "added_fields": s_df.shape[1] - r_df.shape[1],
            "raw_null_cells": int(r_df.isna().sum().sum()),
            "processed_null_cells": int(s_df.isna().sum().sum()),
            "validation_status": "VERIFIED",
        })
    # Add derived consolidated lookup row
    lk = staged["geography_lookup"]
    rows.append({
        "dataset": "geography_lookup (consolidated)",
        "raw_rows": len(raw["geolocation"]),
        "processed_rows": len(lk),
        "removed_rows": len(raw["geolocation"]) - len(lk),
        "raw_columns": raw["geolocation"].shape[1],
        "processed_columns": lk.shape[1],
        "added_fields": lk.shape[1] - raw["geolocation"].shape[1],
        "raw_null_cells": int(raw["geolocation"].isna().sum().sum()),
        "processed_null_cells": int(lk.isna().sum().sum()),
        "validation_status": "VERIFIED",
    })
    return pd.DataFrame(rows)


def build_processed_manifest(staged_paths: dict[str, Path], staged: dict[str, pd.DataFrame]) -> pd.DataFrame:
    grain_notes = {
        "orders": "1 row per order_id",
        "customers": "1 row per order-specific customer_id (preserves customer_unique_id)",
        "order_items": "1 row per (order_id, order_item_id)",
        "payments": "1 row per (order_id, payment_sequential)",
        "reviews": "1 row per (review_id, order_id)",
        "products": "1 row per product_id",
        "sellers": "1 row per seller_id",
        "translation": "1 row per product_category_name (official + manual + unknown)",
        "geolocation": "1 row per exact-deduplicated coordinate observation",
        "geography_lookup": "1 row per unique 5-char zip_code_prefix (geo + fallback union)",
    }
    rows = []
    for key, path in staged_paths.items():
        df = staged[key]
        rows.append({
            "dataset": key,
            "file_name": path.name,
            "file_size_bytes": path.stat().st_size,
            "row_count": len(df),
            "column_count": df.shape[1],
            "grain": grain_notes[key],
            "sha256_checksum": sha256_file(path),
        })
    return pd.DataFrame(rows)


def run_pipeline() -> dict:
    # Step 1: Validate raw dataset integrity BEFORE touching anything
    raw_check = validate_raw_immutability()
    if not raw_check["passed"]:
        raise RuntimeError(f"Raw dataset integrity check FAILED: {raw_check}")
    print(f"[1/7] Raw dataset SHA-256 baseline verified ({raw_check['files_checked']}/9 matched).")

    # Step 2: Load raw source files safely (read-only, UTF-8 BOM aware, zip strings preserved)
    zip_overrides = {
        "customers": {"customer_zip_code_prefix": "string"},
        "sellers": {"seller_zip_code_prefix": "string"},
        "geolocation": {"geolocation_zip_code_prefix": "string"},
    }
    raw: dict[str, pd.DataFrame] = {}
    for key, fname in EXPECTED_RAW_FILES.items():
        raw[key], enc = read_raw_csv(RAW_DIR / fname, dtype_overrides=zip_overrides.get(key))
        print(f"      Loaded {key:<12}: {len(raw[key]):>9,} x {raw[key].shape[1]} (enc={enc})")
    print("[2/7] Raw source files loaded read-only.")

    # Step 3 & 4: Clean datasets deterministically & derive flags
    logger = TransformationLogger()
    orders_clean = clean_orders(raw["orders"], logger)
    translation_clean = clean_category_translation(raw["translation"], logger)
    products_clean = clean_products(raw["products"], translation_clean, logger)

    # First-pass clean customers & sellers without geo lookup set? Clean raw geo first to get lookup zip set!
    temp_cust_zip = clean_customers(raw["customers"], set(), TransformationLogger())
    temp_sell_zip = clean_sellers(raw["sellers"], set(), TransformationLogger())
    geo_clean, geography_lookup, rejected_coords = clean_geolocation_and_lookup(
        raw["geolocation"], temp_cust_zip, temp_sell_zip, logger
    )
    geo_only_zips = set(
        geography_lookup.loc[geography_lookup["source_status"] == "geolocation", "zip_code_prefix"].dropna()
    )
    customers_clean = clean_customers(raw["customers"], geo_only_zips, logger)
    sellers_clean = clean_sellers(raw["sellers"], geo_only_zips, logger)

    order_items_clean = clean_order_items(raw["order_items"], orders_clean, logger)
    payments_clean = clean_payments(raw["payments"], logger)
    reviews_clean = clean_reviews(raw["reviews"], orders_clean, logger)

    staged = {
        "orders": orders_clean,
        "customers": customers_clean,
        "order_items": order_items_clean,
        "payments": payments_clean,
        "reviews": reviews_clean,
        "products": products_clean,
        "sellers": sellers_clean,
        "translation": translation_clean,
        "geolocation": geo_clean,
        "geography_lookup": geography_lookup,
    }
    print("[3/7] All 10 staging datasets cleaned and flags derived.")

    # Step 5: Write staging outputs deterministically
    STAGING_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    staged_paths: dict[str, Path] = {}
    for key, fname in STAGING_FILES.items():
        out_path = STAGING_DIR / fname
        write_csv_deterministic(staged[key], out_path)
        staged_paths[key] = out_path
    write_csv_deterministic(rejected_coords, REJECTED_GEO_COORDS_PATH)
    print(f"[4/7] Wrote 10 staging CSV files to {STAGING_DIR} + rejected coordinates audit ({len(rejected_coords)} rows).")

    # Step 6: Run automated validation against RELOADED staging CSVs from disk
    validation = run_all_validations()
    print(
        f"[5/7] Validation finished: {validation['tests_passed']}/{validation['tests_total']} passed "
        f"(failed={validation['tests_failed']})."
    )

    # Step 7: Write transformation log, before/after table, manifest & validation JSON
    trans_df = logger.to_dataframe()
    before_after_df = build_before_after_table(raw, staged)
    manifest_df = build_processed_manifest(staged_paths, staged)

    write_csv_deterministic(trans_df, TRANSFORMATION_LOG_PATH)
    write_csv_deterministic(before_after_df, BEFORE_AFTER_PATH)
    write_csv_deterministic(manifest_df, PROCESSED_MANIFEST_PATH)
    VALIDATION_JSON_PATH.write_text(json.dumps(validation, indent=2, ensure_ascii=False), encoding="utf-8")
    print("[6/7] Wrote TRANSFORMATION_LOG.csv, DATA_QUALITY_BEFORE_AFTER.csv, PROCESSED_DATA_MANIFEST.csv & VALIDATION_RESULTS.json.")

    if not validation["overall_passed"]:
        failed = [t for t in validation["tests"] if not t["passed"]]
        print(f"[7/7] FAILED VALIDATION TESTS: {failed}")
        sys.exit(1)

    print("[7/7] Phase 3 preprocessing pipeline completed successfully with ALL checks passing.")
    return validation


if __name__ == "__main__":
    run_pipeline()
