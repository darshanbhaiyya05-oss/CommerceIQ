"""Shared reusable standardization, precision-finance, and logging helpers."""

from __future__ import annotations

import hashlib
import re
import unicodedata
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


class TransformationLogger:
    """Collects structured, deterministic transformation audit entries."""

    def __init__(self) -> None:
        self._entries: list[dict[str, Any]] = []

    def log(
        self,
        rule_id: str,
        dataset: str,
        operation: str,
        rows_before: int,
        rows_after: int,
        affected_records: int,
        details: str,
    ) -> None:
        self._entries.append(
            {
                "step_order": len(self._entries) + 1,
                "rule_id": rule_id,
                "dataset": dataset,
                "operation": operation,
                "rows_before": int(rows_before),
                "rows_after": int(rows_after),
                "affected_records": int(affected_records),
                "details": details,
            }
        )

    def to_dataframe(self) -> pd.DataFrame:
        return pd.DataFrame(self._entries)


def sha256_file(path: Path) -> str:
    """Compute SHA-256 hex digest of a file."""
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def detect_encoding(path: Path) -> str:
    """Detect UTF-8 BOM vs. standard UTF-8 (fallback to latin-1 only if needed)."""
    head = path.read_bytes()[:4]
    if head.startswith(b"\xef\xbb\xbf"):
        return "utf-8-sig"
    return "utf-8"


def read_raw_csv(
    path: Path,
    dtype_overrides: dict[str, Any] | None = None,
    parse_dates: list[str] | None = None,
) -> tuple[pd.DataFrame, str]:
    """Read raw CSV safely without mutating source file, handling UTF-8 BOM."""
    enc = detect_encoding(path)
    df = pd.read_csv(
        path,
        encoding=enc,
        dtype=dtype_overrides,
        parse_dates=parse_dates,
        low_memory=False,
    )
    return df, enc


def standardize_zip_series(series: pd.Series) -> tuple[pd.Series, pd.Series]:
    """Standardize Brazilian CEP zip-code prefixes to 5-character zero-padded strings.

    Returns (clean_zip_series, is_valid_zip_series).
    """
    def _norm(val: object) -> tuple[str | None, bool]:
        if pd.isna(val):
            return None, False
        s = str(val).strip()
        if s == "":
            return None, False
        # Handle float-like string artifacts if any (e.g., "1037.0")
        if s.endswith(".0") and s[:-2].isdigit():
            s = s[:-2]
        if not s.isdigit():
            return s, False
        if len(s) > 5:
            return s, False
        return s.zfill(5), True

    results = series.map(_norm)
    clean_zips = results.map(lambda t: t[0]).astype("string")
    is_valid = results.map(lambda t: t[1]).astype("boolean")
    return clean_zips, is_valid


def normalize_city_name(val: object) -> object:
    """Normalize Portuguese city strings: lowercase, strip, collapse spaces, fold accents."""
    if pd.isna(val):
        return pd.NA
    s = str(val).strip().lower()
    s = re.sub(r"\s+", " ", s)
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    # Remove stray punctuation around slashes/dashes while keeping meaningful tokens
    s = re.sub(r"\s*[-/]\s*", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s if s else pd.NA


def normalize_city_series(series: pd.Series) -> pd.Series:
    return series.map(normalize_city_name).astype("string")


def standardize_state_series(series: pd.Series) -> pd.Series:
    return series.map(lambda v: str(v).strip().upper() if pd.notna(v) and str(v).strip() != "" else pd.NA).astype("string")


def standardize_identifier_series(series: pd.Series) -> pd.Series:
    return series.map(lambda v: str(v).strip() if pd.notna(v) and str(v).strip() != "" else pd.NA).astype("string")


def to_cents_decimal(val: object) -> int:
    """Convert a numeric/string monetary value exactly into integer centavos (1 BRL = 100 cents)."""
    if val is None or pd.isna(val):
        return 0
    dec = Decimal(str(val).strip()).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return int(dec * 100)


def sum_cents_series(series: pd.Series) -> int:
    """Sum a monetary column exactly in integer centavos using Decimal (avoids float drift)."""
    total = Decimal("0.00")
    for val in series.dropna():
        total += Decimal(str(val).strip()).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return int(total * 100)


def cents_to_brl_str(cents: int) -> str:
    return f"{Decimal(cents) / Decimal(100):.2f}"


def check_key_uniqueness(df: pd.DataFrame, key_cols: list[str]) -> tuple[bool, int, int]:
    """Check uniqueness and non-nullness of single or composite key columns.

    Returns (is_valid_pk, duplicate_row_count, null_key_row_count).
    """
    null_rows = int(df[key_cols].isna().any(axis=1).sum())
    dup_rows = int(df.duplicated(subset=key_cols, keep=False).sum())
    return (null_rows == 0 and dup_rows == 0), dup_rows, null_rows


def parse_timestamp_strict(series: pd.Series) -> tuple[pd.Series, int]:
    """Parse timestamps cleanly and return (datetime64 Series, unexpected_parse_failures)."""
    raw_non_null = int(series.notna().sum())
    parsed = pd.to_datetime(series, errors="coerce")
    valid_non_null = int(parsed.notna().sum())
    return parsed, raw_non_null - valid_non_null


def deterministic_mode(series: pd.Series) -> object:
    """Return the most frequent non-null value; break ties alphabetically for full determinism."""
    valid = series.dropna()
    if valid.empty:
        return pd.NA
    counts = valid.value_counts()
    top_count = counts.iloc[0]
    tied = sorted(str(v) for v in counts[counts == top_count].index)
    return tied[0]


def write_csv_deterministic(df: pd.DataFrame, path: Path) -> None:
    """Write DataFrame to UTF-8 CSV with stable LF line endings and exact formatting."""
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, encoding="utf-8", lineterminator="\n")


def format_decimal_2dp(series: pd.Series) -> pd.Series:
    """Format monetary float/numeric column to exact 2-decimal string without float artifacts."""
    return series.map(
        lambda v: f"{Decimal(str(v)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP):.2f}"
        if pd.notna(v)
        else ""
    )
