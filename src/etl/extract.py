"""Manifest verification and read-only extraction checks for validated staging CSVs."""

from __future__ import annotations

import csv
import hashlib
from decimal import Decimal
from pathlib import Path
from typing import Any

import pandas as pd

from .config import (
    PROCESSED_MANIFEST_PATH,
    RAW_DIR,
    RAW_MANIFEST_PATH,
    STAGING_DIR,
    STAGING_LOAD_SPEC,
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_manifest_checksums(manifest_path: Path, base_dir: Path, label: str) -> list[dict[str, Any]]:
    """Verify every file listed in a manifest CSV exists and matches size + SHA-256."""
    if not manifest_path.exists():
        raise FileNotFoundError(f"{label} manifest not found: {manifest_path}")

    df = pd.read_csv(manifest_path, dtype={"file_name": str, "sha256_checksum": str})
    results: list[dict[str, Any]] = []
    mismatches: list[str] = []

    for _, row in df.iterrows():
        fname = str(row["file_name"])
        fpath = base_dir / fname
        if not fpath.exists():
            mismatches.append(f"{fname}:missing")
            results.append({"file_name": fname, "ok": False, "reason": "missing"})
            continue

        actual_size = fpath.stat().st_size
        expected_size = int(row["file_size_bytes"])
        actual_sha = sha256_file(fpath)
        expected_sha = str(row["sha256_checksum"])

        ok = (actual_size == expected_size) and (actual_sha == expected_sha)
        if not ok:
            mismatches.append(f"{fname}:checksum_or_size_mismatch")
        results.append({
            "file_name": fname,
            "ok": ok,
            "expected_bytes": expected_size,
            "actual_bytes": actual_size,
            "expected_sha256": expected_sha,
            "actual_sha256": actual_sha,
        })

    if mismatches:
        raise RuntimeError(f"{label} manifest verification FAILED: {mismatches}")
    return results


def verify_all_source_manifests() -> dict[str, Any]:
    """Verify both immutable raw source manifest (9 files) and processed staging manifest (10 files)."""
    raw_res = verify_manifest_checksums(RAW_MANIFEST_PATH, RAW_DIR, "Raw source")
    proc_res = verify_manifest_checksums(PROCESSED_MANIFEST_PATH, STAGING_DIR, "Processed staging")
    return {
        "raw_files_verified": len(raw_res),
        "processed_files_verified": len(proc_res),
        "all_verified": True,
    }


def read_csv_header(path: Path) -> list[str]:
    """Read UTF-8 CSV header columns cleanly (handles BOM safely)."""
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.reader(fh)
        header = next(reader, None)
    if not header:
        raise ValueError(f"CSV header is empty or missing: {path}")
    return [c.strip() for c in header]


def compute_csv_financial_totals() -> dict[str, Decimal]:
    """Compute exact Decimal financial totals directly from processed staging CSVs (for 3-way reconciliation)."""
    orders = pd.read_csv(
        STAGING_DIR / "orders_clean.csv",
        usecols=["order_id", "is_delivered"],
        dtype={"order_id": str},
    )
    deliv_ids = set(orders.loc[orders["is_delivered"].astype(bool), "order_id"])

    items = pd.read_csv(
        STAGING_DIR / "order_items_clean.csv",
        usecols=["order_id", "price", "freight_value"],
        dtype={"order_id": str, "price": str, "freight_value": str},
    )
    pays = pd.read_csv(
        STAGING_DIR / "payments_clean.csv",
        usecols=["order_id", "payment_value"],
        dtype={"order_id": str, "payment_value": str},
    )

    def _sum_dec(series: pd.Series) -> Decimal:
        total = Decimal("0.00")
        for v in series.dropna():
            total += Decimal(str(v).strip())
        return total.quantize(Decimal("0.01"))

    d_items = items[items["order_id"].isin(deliv_ids)]
    d_pays = pays[pays["order_id"].isin(deliv_ids)]

    deliv_gmv = _sum_dec(d_items["price"])
    deliv_frt = _sum_dec(d_items["freight_value"])
    return {
        "all_orders_merchandise": _sum_dec(items["price"]),
        "all_orders_freight": _sum_dec(items["freight_value"]),
        "all_orders_payments": _sum_dec(pays["payment_value"]),
        "delivered_gmv": deliv_gmv,
        "delivered_freight": deliv_frt,
        "delivered_gross": (deliv_gmv + deliv_frt).quantize(Decimal("0.01")),
        "delivered_payments": _sum_dec(d_pays["payment_value"]),
    }


def validate_extract_prerequisites() -> dict[str, Any]:
    """Validate all 10 staging CSV headers and mixed ISO8601 review dates prior to DB load."""
    manifest_info = verify_all_source_manifests()
    headers: dict[str, list[str]] = {}
    for spec in STAGING_LOAD_SPEC:
        fpath = STAGING_DIR / spec["file"]
        headers[spec["table"]] = read_csv_header(fpath)

    # Verify mixed ISO8601 date strings in reviews_clean.csv parse cleanly with zero failures
    rev_dates = pd.read_csv(
        STAGING_DIR / "reviews_clean.csv",
        usecols=["review_creation_date", "review_answer_timestamp"],
        dtype=str,
    )
    for col in ("review_creation_date", "review_answer_timestamp"):
        parsed = pd.to_datetime(rev_dates[col], format="ISO8601", errors="coerce")
        fails = int(rev_dates[col].notna().sum() - parsed.notna().sum())
        if fails > 0:
            raise ValueError(f"reviews_clean.csv column {col} had {fails} ISO8601 parse failures!")

    return {
        **manifest_info,
        "table_headers": headers,
        "review_iso8601_parse_failures": 0,
    }
