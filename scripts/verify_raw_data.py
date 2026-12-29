"""Read-only raw dataset inventory, checksum, schema, and coverage verifier for CommerceIQ.

Phase 1 utility: does NOT modify, clean, filter, or transform any file in data/raw/.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

import pandas as pd

# Ensure UTF-8 stdout on Windows terminals/pipes
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
MANIFEST_PATH = PROJECT_ROOT / "docs" / "DATASET_MANIFEST.csv"
SOURCE_URL = "https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce"

EXPECTED_FILES = [
    "olist_orders_dataset.csv",
    "olist_customers_dataset.csv",
    "olist_order_items_dataset.csv",
    "olist_order_payments_dataset.csv",
    "olist_order_reviews_dataset.csv",
    "olist_products_dataset.csv",
    "olist_sellers_dataset.csv",
    "olist_geolocation_dataset.csv",
    "product_category_name_translation.csv",
]

DATE_COLUMNS = {
    "olist_orders_dataset.csv": [
        "order_purchase_timestamp",
        "order_approved_at",
        "order_delivered_carrier_date",
        "order_delivered_customer_date",
        "order_estimated_delivery_date",
    ],
    "olist_order_items_dataset.csv": [
        "shipping_limit_date",
    ],
    "olist_order_reviews_dataset.csv": [
        "review_creation_date",
        "review_answer_timestamp",
    ],
}

KEY_COLUMNS = {
    "olist_orders_dataset.csv": ["order_id", "customer_id"],
    "olist_customers_dataset.csv": [
        "customer_id",
        "customer_unique_id",
        "customer_zip_code_prefix",
    ],
    "olist_order_items_dataset.csv": [
        "order_id",
        "order_item_id",
        "product_id",
        "seller_id",
    ],
    "olist_order_payments_dataset.csv": ["order_id", "payment_sequential"],
    "olist_order_reviews_dataset.csv": ["review_id", "order_id"],
    "olist_products_dataset.csv": ["product_id", "product_category_name"],
    "olist_sellers_dataset.csv": ["seller_id", "seller_zip_code_prefix"],
    "olist_geolocation_dataset.csv": ["geolocation_zip_code_prefix"],
    "product_category_name_translation.csv": [
        "product_category_name",
        "product_category_name_english",
    ],
}

COMPOSITE_CANDIDATE_KEYS = {
    "olist_order_items_dataset.csv": ["order_id", "order_item_id"],
    "olist_order_payments_dataset.csv": ["order_id", "payment_sequential"],
    "olist_order_reviews_dataset.csv": ["review_id", "order_id"],
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def detect_encoding_and_delimiter(path: Path) -> tuple[str, bool, str]:
    raw_head = path.read_bytes()[:4096]
    has_bom = raw_head.startswith(b"\xef\xbb\xbf")
    encoding = "utf-8-sig" if has_bom else "utf-8"
    try:
        sample = raw_head.decode(encoding)
    except UnicodeDecodeError:
        encoding = "latin-1"
        has_bom = False
        sample = raw_head.decode(encoding)

    first_line = sample.splitlines()[0] if sample.splitlines() else ""
    delimiter = ","
    try:
        dialect = csv.Sniffer().sniff(first_line, delimiters=",;\t|")
        delimiter = dialect.delimiter
    except csv.Error:
        if first_line.count(";") > first_line.count(","):
            delimiter = ";"
    return encoding, has_bom, delimiter


def compare_against_manifest(manifest_rows: list[dict], manifest_path: Path) -> dict:
    """Compare current file metadata and SHA-256 checksums against baseline manifest without overwriting it."""
    if not manifest_path.exists():
        return {"baseline_exists": False, "all_matched": False, "mismatches": ["manifest_missing"]}

    baseline_df = pd.read_csv(manifest_path, dtype={"file_name": str, "sha256_checksum": str})
    baseline_map = {row["file_name"]: row for _, row in baseline_df.iterrows()}

    comparisons = []
    mismatches = []
    for cur in manifest_rows:
        fname = cur["file_name"]
        base = baseline_map.get(fname)
        if base is None:
            mismatches.append(f"{fname}:missing_in_baseline")
            comparisons.append({"file_name": fname, "matched": False, "reason": "missing_in_baseline"})
            continue

        diffs = []
        if int(cur["file_size_bytes"]) != int(base["file_size_bytes"]):
            diffs.append(f"size:{cur['file_size_bytes']}!={int(base['file_size_bytes'])}")
        if int(cur["row_count"]) != int(base["row_count"]):
            diffs.append(f"rows:{cur['row_count']}!={int(base['row_count'])}")
        if int(cur["column_count"]) != int(base["column_count"]):
            diffs.append(f"cols:{cur['column_count']}!={int(base['column_count'])}")
        if str(cur["sha256_checksum"]) != str(base["sha256_checksum"]):
            diffs.append("sha256_mismatch")

        matched = len(diffs) == 0
        if not matched:
            mismatches.append(f"{fname}:{','.join(diffs)}")
        comparisons.append(
            {
                "file_name": fname,
                "matched": matched,
                "diffs": diffs,
                "baseline_sha256": str(base["sha256_checksum"]),
                "current_sha256": str(cur["sha256_checksum"]),
            }
        )

    extra_in_baseline = sorted(set(baseline_map.keys()) - {r["file_name"] for r in manifest_rows})
    for fname in extra_in_baseline:
        mismatches.append(f"{fname}:extra_in_baseline")

    return {
        "baseline_exists": True,
        "baseline_manifest": str(manifest_path),
        "files_checked": len(manifest_rows),
        "all_matched": len(mismatches) == 0,
        "mismatches": mismatches,
        "comparisons": comparisons,
    }


def verify_all(write_manifest: bool = False, compare_baseline: bool = True) -> dict:
    actual_files = sorted(p.name for p in RAW_DIR.iterdir() if p.is_file())
    missing_files = sorted(set(EXPECTED_FILES) - set(actual_files))
    unexpected_files = sorted(set(actual_files) - set(EXPECTED_FILES))

    manifest_rows = []
    details = {}

    for fname in EXPECTED_FILES:
        fpath = RAW_DIR / fname
        if not fpath.exists():
            manifest_rows.append(
                {
                    "file_name": fname,
                    "file_size_bytes": 0,
                    "file_size_mb": 0.0,
                    "row_count": 0,
                    "column_count": 0,
                    "sha256_checksum": "",
                    "source_url": SOURCE_URL,
                    "verification_status": "MISSING",
                }
            )
            continue

        file_size = fpath.stat().st_size
        checksum = sha256_file(fpath)
        encoding, has_bom, delimiter = detect_encoding_and_delimiter(fpath)

        # Read with pandas (read-only) to infer dtypes and check readability
        # Verify full UTF-8 decodability strictly across the entire file
        utf8_clean = True
        try:
            with fpath.open("r", encoding=encoding, newline="") as fh:
                reader = csv.reader(fh, delimiter=delimiter)
                header = next(reader, None)
                csv_row_count = sum(1 for _ in reader)
        except UnicodeDecodeError:
            utf8_clean = False
            header = None
            csv_row_count = -1

        df = pd.read_csv(fpath, encoding=encoding, sep=delimiter, low_memory=False)
        row_count, col_count = df.shape

        status = "VERIFIED"
        issues = []
        if file_size == 0:
            status = "FAILED"
            issues.append("empty_file")
        if header is None or len(header) == 0:
            status = "FAILED"
            issues.append("missing_header")
        if not utf8_clean:
            status = "WARNING"
            issues.append("encoding_fallback")
        if csv_row_count != row_count:
            status = "WARNING"
            issues.append(f"csv_vs_pandas_rows:{csv_row_count}!={row_count}")

        # Column schema & null counts
        col_info = []
        for col in df.columns:
            null_cnt = int(df[col].isna().sum())
            col_info.append(
                {
                    "column": col,
                    "inferred_dtype": str(df[col].dtype),
                    "null_count": null_cnt,
                    "non_null_count": int(row_count - null_cnt),
                    "distinct_non_null": int(df[col].nunique(dropna=True)),
                    "sample_value": (
                        str(df[col].dropna().iloc[0])[:60]
                        if df[col].notna().any()
                        else None
                    ),
                }
            )

        # Key uniqueness checks (read-only)
        key_checks = {}
        for kcol in KEY_COLUMNS.get(fname, []):
            if kcol in df.columns:
                n_unique = int(df[kcol].nunique(dropna=True))
                n_null = int(df[kcol].isna().sum())
                key_checks[kcol] = {
                    "distinct_non_null": n_unique,
                    "nulls": n_null,
                    "is_unique_non_null": (n_unique == row_count and n_null == 0),
                }

        comp_checks = {}
        if fname in COMPOSITE_CANDIDATE_KEYS:
            cols = COMPOSITE_CANDIDATE_KEYS[fname]
            if all(c in df.columns for c in cols):
                dupes = int(df.duplicated(subset=cols, keep=False).sum())
                comp_checks["+".join(cols)] = {
                    "duplicate_rows_on_key": dupes,
                    "is_unique": dupes == 0,
                }

        exact_dupes = int(df.duplicated().sum())

        # Date coverage checks (read-only, no mutation)
        date_checks = {}
        for dcol in DATE_COLUMNS.get(fname, []):
            if dcol in df.columns:
                parsed = pd.to_datetime(df[dcol], errors="coerce")
                valid = parsed.dropna()
                date_checks[dcol] = {
                    "non_null_raw": int(df[dcol].notna().sum()),
                    "parsed_valid": int(valid.shape[0]),
                    "parse_failures": int(df[dcol].notna().sum() - valid.shape[0]),
                    "min": str(valid.min()) if not valid.empty else None,
                    "max": str(valid.max()) if not valid.empty else None,
                    "years": sorted(int(y) for y in valid.dt.year.unique())
                    if not valid.empty
                    else [],
                }

        details[fname] = {
            "file_size_bytes": file_size,
            "encoding": encoding,
            "utf8_bom": has_bom,
            "delimiter": delimiter,
            "csv_row_count": csv_row_count,
            "pandas_row_count": row_count,
            "column_count": col_count,
            "exact_duplicate_rows": exact_dupes,
            "sha256": checksum,
            "status": status,
            "issues": issues,
            "raw_header": header,
            "columns": col_info,
            "key_checks": key_checks,
            "composite_key_checks": comp_checks,
            "date_checks": date_checks,
        }

        manifest_rows.append(
            {
                "file_name": fname,
                "file_size_bytes": file_size,
                "file_size_mb": round(file_size / (1024 * 1024), 4),
                "row_count": row_count,
                "column_count": col_count,
                "sha256_checksum": checksum,
                "source_url": SOURCE_URL,
                "verification_status": status,
            }
        )

    baseline_comparison = None
    if compare_baseline:
        baseline_comparison = compare_against_manifest(manifest_rows, MANIFEST_PATH)

    if write_manifest:
        MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(manifest_rows).to_csv(MANIFEST_PATH, index=False, encoding="utf-8")

    all_files_ok = (
        len(missing_files) == 0
        and len(unexpected_files) == 0
        and all(info["status"] == "VERIFIED" for info in details.values())
    )
    baseline_ok = True if not compare_baseline else bool(baseline_comparison["all_matched"])

    return {
        "raw_dir": str(RAW_DIR),
        "actual_files": actual_files,
        "missing_files": missing_files,
        "unexpected_files": unexpected_files,
        "manifest_path": str(MANIFEST_PATH),
        "manifest_overwritten": write_manifest,
        "all_files_verified": all_files_ok,
        "baseline_comparison": baseline_comparison,
        "overall_ok": all_files_ok and baseline_ok,
        "files": details,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read-only raw dataset verifier and SHA-256 baseline checker for CommerceIQ."
    )
    parser.add_argument(
        "--write-manifest",
        action="store_true",
        help="Write/overwrite docs/DATASET_MANIFEST.csv (disabled by default to preserve baseline).",
    )
    parser.add_argument(
        "--no-compare",
        action="store_true",
        help="Skip comparing current files against existing docs/DATASET_MANIFEST.csv.",
    )
    parser.add_argument(
        "--output-json",
        type=Path,
        default=None,
        help="Write UTF-8 JSON report directly to a file instead of stdout.",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Print compact verification summary instead of full JSON payload.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    summary = verify_all(write_manifest=args.write_manifest, compare_baseline=not args.no_compare)

    if args.output_json is not None:
        args.output_json.parent.mkdir(parents=True, exist_ok=True)
        args.output_json.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    if args.quiet:
        print(f"overall_ok={summary['overall_ok']}")
        print(f"all_files_verified={summary['all_files_verified']}")
        print(f"manifest_overwritten={summary['manifest_overwritten']}")
        print(f"missing_files={summary['missing_files']}")
        print(f"unexpected_files={summary['unexpected_files']}")
        bc = summary["baseline_comparison"]
        if bc is not None:
            print(f"baseline_all_matched={bc['all_matched']}")
            print(f"baseline_files_checked={bc['files_checked']}")
            if bc["mismatches"]:
                print(f"baseline_mismatches={bc['mismatches']}")
        for fname, info in summary["files"].items():
            print(
                f"  - {fname}: {info['pandas_row_count']}x{info['column_count']} | "
                f"{info['file_size_bytes']} B | enc={info['encoding']} | status={info['status']}"
            )
    elif args.output_json is None:
        print(json.dumps(summary, indent=2, ensure_ascii=False))

    sys.exit(0 if summary["overall_ok"] else 1)
