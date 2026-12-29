"""Comprehensive read-only profiling and EDA engine for CommerceIQ Phase 2.

Strictly read-only on data/raw/:
- Never writes, modifies, deduplicates, imputes, or overwrites any raw CSV file.
- Preserves Brazilian zip-code prefixes as 5-character zero-padded strings in memory.
- Reads product_category_name_translation.csv with utf-8-sig (handles BOM).
- Outputs machine-readable aggregated summaries to reports/phase_2/summaries/
  and exploratory figures to reports/phase_2/figures/.
"""

from __future__ import annotations

import json
import sys
import unicodedata
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd
import seaborn as sns
from scipy import stats

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
SUMMARY_DIR = PROJECT_ROOT / "reports" / "phase_2" / "summaries"
FIGURE_DIR = PROJECT_ROOT / "reports" / "phase_2" / "figures"

# Consistent visual theme for exploratory figures
sns.set_theme(style="whitegrid", context="notebook")
plt.rcParams.update({
    "figure.dpi": 140,
    "savefig.bbox": "tight",
    "axes.titlesize": 13,
    "axes.titleweight": "bold",
    "axes.labelsize": 10.5,
    "font.size": 9.5,
})
PRIMARY_COLOR = "#1F4E79"
ACCENT_COLOR = "#D95F02"
TEAL_COLOR = "#1B9E77"
MUTED_COLOR = "#6C757D"
WARN_COLOR = "#C0392B"

# Approximate geographic bounding box for Brazil (mainland + coastal islands)
BRAZIL_LAT_MIN, BRAZIL_LAT_MAX = -34.0, 5.5
BRAZIL_LNG_MIN, BRAZIL_LNG_MAX = -74.5, -32.0  # includes Fernando de Noronha (~-32.4)

STATE_TO_REGION = {
    "AC": "North", "AP": "North", "AM": "North", "PA": "North",
    "RO": "North", "RR": "North", "TO": "North",
    "AL": "Northeast", "BA": "Northeast", "CE": "Northeast", "MA": "Northeast",
    "PB": "Northeast", "PE": "Northeast", "PI": "Northeast", "RN": "Northeast", "SE": "Northeast",
    "DF": "Central-West", "GO": "Central-West", "MT": "Central-West", "MS": "Central-West",
    "ES": "Southeast", "MG": "Southeast", "RJ": "Southeast", "SP": "Southeast",
    "PR": "South", "RS": "South", "SC": "South",
}


def normalize_text_ascii(series: pd.Series) -> pd.Series:
    """Normalize Portuguese city strings in memory: lowercase, strip, collapse spaces, remove accents."""
    def _clean(val: object) -> object:
        if pd.isna(val):
            return val
        s = str(val).strip().lower()
        s = " ".join(s.split())
        s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
        return s
    return series.map(_clean)


def load_raw_tables() -> dict[str, pd.DataFrame]:
    """Load all 9 raw Olist CSV files read-only, preserving zip prefixes as zero-padded strings."""
    zip_conv = lambda v: str(v).strip().zfill(5) if pd.notna(v) and str(v).strip() != "" else np.nan
    tables = {
        "orders": pd.read_csv(
            RAW_DIR / "olist_orders_dataset.csv",
            parse_dates=[
                "order_purchase_timestamp",
                "order_approved_at",
                "order_delivered_carrier_date",
                "order_delivered_customer_date",
                "order_estimated_delivery_date",
            ],
            low_memory=False,
        ),
        "customers": pd.read_csv(
            RAW_DIR / "olist_customers_dataset.csv",
            converters={"customer_zip_code_prefix": zip_conv},
            low_memory=False,
        ),
        "order_items": pd.read_csv(
            RAW_DIR / "olist_order_items_dataset.csv",
            parse_dates=["shipping_limit_date"],
            low_memory=False,
        ),
        "payments": pd.read_csv(
            RAW_DIR / "olist_order_payments_dataset.csv",
            low_memory=False,
        ),
        "reviews": pd.read_csv(
            RAW_DIR / "olist_order_reviews_dataset.csv",
            parse_dates=["review_creation_date", "review_answer_timestamp"],
            low_memory=False,
        ),
        "products": pd.read_csv(
            RAW_DIR / "olist_products_dataset.csv",
            low_memory=False,
        ),
        "sellers": pd.read_csv(
            RAW_DIR / "olist_sellers_dataset.csv",
            converters={"seller_zip_code_prefix": zip_conv},
            low_memory=False,
        ),
        "geolocation": pd.read_csv(
            RAW_DIR / "olist_geolocation_dataset.csv",
            converters={"geolocation_zip_code_prefix": zip_conv},
            low_memory=False,
        ),
        "translation": pd.read_csv(
            RAW_DIR / "product_category_name_translation.csv",
            encoding="utf-8-sig",
            low_memory=False,
        ),
    }
    return tables


def profile_datasets(tables: dict[str, pd.DataFrame]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Task 3: Dataset-level and column-level profiling across all 9 datasets."""
    ds_rows = []
    col_rows = []
    for name, df in tables.items():
        n_rows, n_cols = df.shape
        total_cells = n_rows * n_cols
        null_cells = int(df.isna().sum().sum())
        exact_dupes = int(df.duplicated().sum())
        mem_mb = df.memory_usage(deep=True).sum() / (1024 * 1024)
        ds_rows.append({
            "dataset": name,
            "rows": n_rows,
            "columns": n_cols,
            "total_cells": total_cells,
            "null_cells": null_cells,
            "null_pct": round(100.0 * null_cells / total_cells, 4) if total_cells else 0.0,
            "exact_duplicate_rows": exact_dupes,
            "exact_duplicate_pct": round(100.0 * exact_dupes / n_rows, 4) if n_rows else 0.0,
            "memory_mb": round(mem_mb, 2),
        })

        for col in df.columns:
            s = df[col]
            null_cnt = int(s.isna().sum())
            non_null = int(n_rows - null_cnt)
            distinct = int(s.nunique(dropna=True))
            rec = {
                "dataset": name,
                "column": col,
                "dtype": str(s.dtype),
                "non_null": non_null,
                "null_count": null_cnt,
                "null_pct": round(100.0 * null_cnt / n_rows, 4) if n_rows else 0.0,
                "distinct_non_null": distinct,
                "is_unique_non_null": bool(distinct == n_rows and null_cnt == 0),
                "min": None, "p01": None, "p05": None, "p25": None,
                "median": None, "mean": None, "std": None,
                "p75": None, "p95": None, "p99": None, "max": None,
                "top_value": None, "top_value_count": None, "top_value_pct": None,
            }
            if pd.api.types.is_numeric_dtype(s) and non_null > 0:
                valid = s.dropna()
                rec["min"] = round(float(valid.min()), 4)
                rec["p01"] = round(float(valid.quantile(0.01)), 4)
                rec["p05"] = round(float(valid.quantile(0.05)), 4)
                rec["p25"] = round(float(valid.quantile(0.25)), 4)
                rec["median"] = round(float(valid.median()), 4)
                rec["mean"] = round(float(valid.mean()), 4)
                rec["std"] = round(float(valid.std()), 4)
                rec["p75"] = round(float(valid.quantile(0.75)), 4)
                rec["p95"] = round(float(valid.quantile(0.95)), 4)
                rec["p99"] = round(float(valid.quantile(0.99)), 4)
                rec["max"] = round(float(valid.max()), 4)
            elif pd.api.types.is_datetime64_any_dtype(s) and non_null > 0:
                valid = s.dropna()
                rec["min"] = str(valid.min())
                rec["max"] = str(valid.max())
            elif non_null > 0:
                vc = s.value_counts(dropna=True)
                rec["top_value"] = str(vc.index[0])[:60]
                rec["top_value_count"] = int(vc.iloc[0])
                rec["top_value_pct"] = round(100.0 * int(vc.iloc[0]) / n_rows, 2)
            col_rows.append(rec)

    return pd.DataFrame(ds_rows), pd.DataFrame(col_rows)


def analyze_orders(orders: pd.DataFrame) -> tuple[dict, pd.DataFrame, pd.DataFrame]:
    """Task 4: Order statuses, missing timestamps by status, chronological anomalies, durations."""
    ts_cols = [
        "order_approved_at",
        "order_delivered_carrier_date",
        "order_delivered_customer_date",
    ]
    status_counts = orders["order_status"].value_counts().rename("order_count").reset_index()
    status_counts["pct_of_orders"] = (100.0 * status_counts["order_count"] / len(orders)).round(4)

    missing_by_status = orders.groupby("order_status")[ts_cols].apply(lambda g: g.isna().sum()).reset_index()
    missing_by_status = status_counts[["order_status", "order_count"]].merge(missing_by_status, on="order_status")

    # Chronological checks
    anomalies = {
        "delivered_missing_delivered_date": int(((orders["order_status"] == "delivered") & orders["order_delivered_customer_date"].isna()).sum()),
        "delivered_missing_carrier_date": int(((orders["order_status"] == "delivered") & orders["order_delivered_carrier_date"].isna()).sum()),
        "delivered_missing_approved_at": int(((orders["order_status"] == "delivered") & orders["order_approved_at"].isna()).sum()),
        "non_delivered_with_delivered_date": int(((orders["order_status"] != "delivered") & orders["order_delivered_customer_date"].notna()).sum()),
        "approved_before_purchase": int((orders["order_approved_at"] < orders["order_purchase_timestamp"]).sum()),
        "carrier_before_approved": int((orders["order_delivered_carrier_date"] < orders["order_approved_at"]).sum()),
        "carrier_before_purchase": int((orders["order_delivered_carrier_date"] < orders["order_purchase_timestamp"]).sum()),
        "delivery_before_carrier": int((orders["order_delivered_customer_date"] < orders["order_delivered_carrier_date"]).sum()),
        "delivery_before_purchase": int((orders["order_delivered_customer_date"] < orders["order_purchase_timestamp"]).sum()),
        "estimated_before_purchase": int((orders["order_estimated_delivery_date"] < orders["order_purchase_timestamp"]).sum()),
    }

    # Duration metrics (delivered orders with required timestamps)
    deliv = orders[orders["order_status"] == "delivered"].copy()
    deliv["approval_hours"] = (deliv["order_approved_at"] - deliv["order_purchase_timestamp"]).dt.total_seconds() / 3600.0
    deliv["dispatch_days"] = (deliv["order_delivered_carrier_date"] - deliv["order_approved_at"]).dt.total_seconds() / 86400.0
    deliv["transit_days"] = (deliv["order_delivered_customer_date"] - deliv["order_delivered_carrier_date"]).dt.total_seconds() / 86400.0
    deliv["total_delivery_days"] = (deliv["order_delivered_customer_date"] - deliv["order_purchase_timestamp"]).dt.total_seconds() / 86400.0
    deliv["delay_vs_est_days"] = (deliv["order_delivered_customer_date"] - deliv["order_estimated_delivery_date"]).dt.total_seconds() / 86400.0
    deliv["delay_vs_est_date_only"] = (
        deliv["order_delivered_customer_date"].dt.normalize() - deliv["order_estimated_delivery_date"].dt.normalize()
    ).dt.days

    def _dist(s: pd.Series) -> dict:
        v = s.dropna()
        return {
            "count": int(len(v)),
            "min": round(float(v.min()), 2),
            "p25": round(float(v.quantile(0.25)), 2),
            "median": round(float(v.median()), 2),
            "mean": round(float(v.mean()), 2),
            "p75": round(float(v.quantile(0.75)), 2),
            "p95": round(float(v.quantile(0.95)), 2),
            "p99": round(float(v.quantile(0.99)), 2),
            "max": round(float(v.max()), 2),
        }

    total_n = len(orders)
    status_map = orders["order_status"].value_counts().to_dict()
    delivered_n = int(status_map.get("delivered", 0))
    canceled_n = int(status_map.get("canceled", 0))
    unavailable_n = int(status_map.get("unavailable", 0))

    late_ts_mask = deliv["order_delivered_customer_date"].notna() & (deliv["order_delivered_customer_date"] > deliv["order_estimated_delivery_date"])
    late_date_mask = deliv["order_delivered_customer_date"].notna() & (deliv["delay_vs_est_date_only"] > 0)
    deliv_with_date = int(deliv["order_delivered_customer_date"].notna().sum())

    summary = {
        "total_orders": total_n,
        "status_counts": {k: int(v) for k, v in status_map.items()},
        "completion_rate_pct": round(100.0 * delivered_n / total_n, 4),
        "canceled_rate_pct": round(100.0 * canceled_n / total_n, 4),
        "unavailable_rate_pct": round(100.0 * unavailable_n / total_n, 4),
        "canceled_plus_unavailable_rate_pct": round(100.0 * (canceled_n + unavailable_n) / total_n, 4),
        "chronological_anomalies": anomalies,
        "delivered_durations": {
            "approval_hours": _dist(deliv["approval_hours"]),
            "dispatch_days": _dist(deliv["dispatch_days"]),
            "transit_days": _dist(deliv["transit_days"]),
            "total_delivery_days": _dist(deliv["total_delivery_days"]),
            "delay_vs_est_days_exact_ts": _dist(deliv["delay_vs_est_days"]),
        },
        "delivery_outliers": {
            "gt_30_days": int((deliv["total_delivery_days"] > 30).sum()),
            "gt_60_days": int((deliv["total_delivery_days"] > 60).sum()),
            "gt_90_days": int((deliv["total_delivery_days"] > 90).sum()),
            "gt_180_days": int((deliv["total_delivery_days"] > 180).sum()),
        },
        "late_delivery_exact_ts": {
            "delivered_with_timestamp": deliv_with_date,
            "late_orders": int(late_ts_mask.sum()),
            "late_pct": round(100.0 * int(late_ts_mask.sum()) / deliv_with_date, 2),
        },
        "late_delivery_date_only": {
            "delivered_with_timestamp": deliv_with_date,
            "late_orders": int(late_date_mask.sum()),
            "late_pct": round(100.0 * int(late_date_mask.sum()) / deliv_with_date, 2),
        },
    }
    return summary, status_counts, missing_by_status


def analyze_temporal(tables: dict[str, pd.DataFrame]) -> tuple[dict, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Task 5: Temporal coverage, monthly/quarterly/yearly GMV (delivered excl. freight), seasonality."""
    orders = tables["orders"]
    items = tables["order_items"]
    customers = tables["customers"]

    item_agg = items.groupby("order_id", as_index=False).agg(
        merch_value=("price", "sum"),
        freight_value=("freight_value", "sum"),
        item_count=("order_item_id", "count"),
    )
    ord_full = (
        orders[["order_id", "customer_id", "order_status", "order_purchase_timestamp"]]
        .merge(customers[["customer_id", "customer_unique_id"]], on="customer_id", how="left")
        .merge(item_agg, on="order_id", how="left")
    )
    ord_full["year_month"] = ord_full["order_purchase_timestamp"].dt.to_period("M").astype(str)
    ord_full["year_quarter"] = ord_full["order_purchase_timestamp"].dt.to_period("Q").astype(str)
    ord_full["year"] = ord_full["order_purchase_timestamp"].dt.year
    ord_full["purchase_date"] = ord_full["order_purchase_timestamp"].dt.date
    ord_full["is_delivered"] = ord_full["order_status"] == "delivered"
    ord_full["delivered_gmv"] = np.where(ord_full["is_delivered"], ord_full["merch_value"].fillna(0.0), 0.0)
    ord_full["delivered_freight"] = np.where(ord_full["is_delivered"], ord_full["freight_value"].fillna(0.0), 0.0)

    monthly = ord_full.groupby("year_month", as_index=False).agg(
        total_orders=("order_id", "count"),
        delivered_orders=("is_delivered", "sum"),
        canceled_orders=("order_status", lambda s: int((s == "canceled").sum())),
        unavailable_orders=("order_status", lambda s: int((s == "unavailable").sum())),
        delivered_gmv_brl=("delivered_gmv", "sum"),
        delivered_freight_brl=("delivered_freight", "sum"),
        unique_customers_all=("customer_unique_id", "nunique"),
        active_purchase_days=("purchase_date", "nunique"),
        first_purchase_date=("purchase_date", "min"),
        last_purchase_date=("purchase_date", "max"),
    )
    monthly["days_in_calendar_month"] = pd.to_datetime(monthly["year_month"] + "-01").dt.days_in_month
    monthly["day_coverage_pct"] = (100.0 * monthly["active_purchase_days"] / monthly["days_in_calendar_month"]).round(1)
    monthly["delivered_gmv_brl"] = monthly["delivered_gmv_brl"].round(2)
    monthly["delivered_freight_brl"] = monthly["delivered_freight_brl"].round(2)
    monthly["delivered_gross_brl"] = (monthly["delivered_gmv_brl"] + monthly["delivered_freight_brl"]).round(2)
    monthly["delivered_aov_brl"] = np.where(
        monthly["delivered_orders"] > 0,
        (monthly["delivered_gmv_brl"] / monthly["delivered_orders"]).round(2),
        0.0,
    )

    # Identify missing calendar months inside min..max span
    all_months = pd.period_range(monthly["year_month"].min(), monthly["year_month"].max(), freq="M").astype(str)
    missing_months = sorted(set(all_months) - set(monthly["year_month"]))

    quarterly = ord_full.groupby("year_quarter", as_index=False).agg(
        total_orders=("order_id", "count"),
        delivered_orders=("is_delivered", "sum"),
        delivered_gmv_brl=("delivered_gmv", "sum"),
    )
    quarterly["delivered_gmv_brl"] = quarterly["delivered_gmv_brl"].round(2)

    yearly = ord_full.groupby("year", as_index=False).agg(
        total_orders=("order_id", "count"),
        delivered_orders=("is_delivered", "sum"),
        delivered_gmv_brl=("delivered_gmv", "sum"),
        active_months=("year_month", "nunique"),
    )
    yearly["delivered_gmv_brl"] = yearly["delivered_gmv_brl"].round(2)

    # Complete continuous months definition: full calendar-day coverage (>=95% active days) & no boundary truncation
    complete_months = monthly[monthly["day_coverage_pct"] >= 95.0]["year_month"].tolist()
    dow_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    dow_counts = (
        ord_full["order_purchase_timestamp"].dt.day_name().value_counts().reindex(dow_order).fillna(0).astype(int).to_dict()
    )
    hour_counts = ord_full["order_purchase_timestamp"].dt.hour.value_counts().sort_index().astype(int).to_dict()

    # Check overlapping complete months for YoY
    set_2017 = {m[5:] for m in complete_months if m.startswith("2017-")}
    set_2018 = {m[5:] for m in complete_months if m.startswith("2018-")}
    yoy_months = sorted(set_2017 & set_2018)

    summary = {
        "first_order_ts": str(orders["order_purchase_timestamp"].min()),
        "last_order_ts": str(orders["order_purchase_timestamp"].max()),
        "calendar_months_in_span": len(all_months),
        "months_with_orders": len(monthly),
        "missing_calendar_months": missing_months,
        "incomplete_or_sparse_months": monthly[monthly["day_coverage_pct"] < 95.0][
            ["year_month", "total_orders", "active_purchase_days", "days_in_calendar_month", "day_coverage_pct"]
        ].to_dict(orient="records"),
        "complete_months_count": len(complete_months),
        "complete_months_range": [complete_months[0], complete_months[-1]] if complete_months else [],
        "yoy_comparable_month_numbers": yoy_months,
        "total_delivered_gmv_brl": round(float(ord_full["delivered_gmv"].sum()), 2),
        "total_delivered_freight_brl": round(float(ord_full["delivered_freight"].sum()), 2),
        "total_delivered_gross_brl": round(float((ord_full["delivered_gmv"] + ord_full["delivered_freight"]).sum()), 2),
        "delivered_orders_count": int(ord_full["is_delivered"].sum()),
        "overall_delivered_aov_gmv_brl": round(float(ord_full["delivered_gmv"].sum() / ord_full["is_delivered"].sum()), 2),
        "day_of_week_orders": dow_counts,
        "hour_of_day_orders": hour_counts,
    }
    return summary, monthly, quarterly, yearly


def analyze_customers(tables: dict[str, pd.DataFrame]) -> tuple[dict, pd.DataFrame, pd.DataFrame]:
    """Task 6: Persistent customer IDs, repeat rates, location drift, RFM, cohorts."""
    orders = tables["orders"]
    customers = tables["customers"]
    items = tables["order_items"]

    item_agg = items.groupby("order_id", as_index=False).agg(merch_value=("price", "sum"))
    df = (
        orders[["order_id", "customer_id", "order_status", "order_purchase_timestamp"]]
        .merge(customers, on="customer_id", how="left")
        .merge(item_agg, on="order_id", how="left")
    )
    df["merch_value"] = df["merch_value"].fillna(0.0)
    df["city_norm"] = normalize_text_ascii(df["customer_city"])

    # All-order frequency
    freq_all = df.groupby("customer_unique_id")["order_id"].nunique()
    freq_all_dist = freq_all.value_counts().sort_index().to_dict()

    # Delivered-order frequency & spend
    deliv = df[df["order_status"] == "delivered"].copy()
    freq_deliv = deliv.groupby("customer_unique_id")["order_id"].nunique()
    freq_deliv_dist = freq_deliv.value_counts().sort_index().to_dict()

    # Time between purchases (all orders and delivered orders)
    def _interpurchase(sub: pd.DataFrame) -> dict:
        s = sub.sort_values(["customer_unique_id", "order_purchase_timestamp"])
        s["prev_ts"] = s.groupby("customer_unique_id")["order_purchase_timestamp"].shift(1)
        gaps = (s["order_purchase_timestamp"] - s["prev_ts"]).dt.total_seconds().dropna() / 86400.0
        if gaps.empty:
            return {}
        return {
            "repeat_transitions": int(len(gaps)),
            "same_day_pct": round(100.0 * int((gaps < 1.0).sum()) / len(gaps), 2),
            "min_days": round(float(gaps.min()), 2),
            "p25_days": round(float(gaps.quantile(0.25)), 2),
            "median_days": round(float(gaps.median()), 2),
            "mean_days": round(float(gaps.mean()), 2),
            "p75_days": round(float(gaps.quantile(0.75)), 2),
            "p95_days": round(float(gaps.quantile(0.95)), 2),
            "max_days": round(float(gaps.max()), 2),
        }

    # Location drift per customer_unique_id (important for dim_customers grain!)
    loc_drift = df.groupby("customer_unique_id").agg(
        n_orders=("order_id", "nunique"),
        n_zips=("customer_zip_code_prefix", "nunique"),
        n_cities_raw=("customer_city", "nunique"),
        n_cities_norm=("city_norm", "nunique"),
        n_states=("customer_state", "nunique"),
    )
    multi_order_loc = loc_drift[loc_drift["n_orders"] > 1]

    # RFM (delivered orders, reference date = max purchase ts + 1 day)
    ref_date = orders["order_purchase_timestamp"].max() + pd.Timedelta(days=1)
    rfm = deliv.groupby("customer_unique_id", as_index=False).agg(
        last_purchase=("order_purchase_timestamp", "max"),
        first_purchase=("order_purchase_timestamp", "min"),
        frequency=("order_id", "nunique"),
        monetary_gmv=("merch_value", "sum"),
    )
    rfm["recency_days"] = (ref_date - rfm["last_purchase"]).dt.total_seconds() / 86400.0

    # Monthly customer cohorts (delivered orders, using complete period 2017-01 to 2018-08 for clean visual table)
    deliv["order_month"] = deliv["order_purchase_timestamp"].dt.to_period("M")
    first_m = deliv.groupby("customer_unique_id")["order_month"].min().rename("cohort_month")
    deliv = deliv.merge(first_m, on="customer_unique_id", how="left")
    deliv["period_index"] = (deliv["order_month"] - deliv["cohort_month"]).apply(lambda p: p.n)

    cohort_counts = (
        deliv[deliv["cohort_month"] >= "2017-01"]
        .groupby(["cohort_month", "period_index"])["customer_unique_id"]
        .nunique()
        .unstack(fill_value=0)
    )
    cohort_sizes = cohort_counts[0]
    cohort_pct = cohort_counts.divide(cohort_sizes, axis=0).mul(100.0).round(3)
    cohort_counts.index = cohort_counts.index.astype(str)
    cohort_pct.index = cohort_pct.index.astype(str)

    # Top spend concentration (delivered GMV)
    rfm_sorted = rfm.sort_values("monetary_gmv", ascending=False)
    total_m = float(rfm_sorted["monetary_gmv"].sum())
    n_c = len(rfm_sorted)
    top_1pct_share = 100.0 * float(rfm_sorted.head(max(1, int(0.01 * n_c)))["monetary_gmv"].sum()) / total_m
    top_10pct_share = 100.0 * float(rfm_sorted.head(max(1, int(0.10 * n_c)))["monetary_gmv"].sum()) / total_m
    top_20pct_share = 100.0 * float(rfm_sorted.head(max(1, int(0.20 * n_c)))["monetary_gmv"].sum()) / total_m

    summary = {
        "total_orders": int(df["order_id"].nunique()),
        "total_customer_id": int(df["customer_id"].nunique()),
        "total_customer_unique_id": int(df["customer_unique_id"].nunique()),
        "all_orders_one_time_customers": int((freq_all == 1).sum()),
        "all_orders_repeat_customers": int((freq_all > 1).sum()),
        "all_orders_repeat_rate_pct": round(100.0 * int((freq_all > 1).sum()) / len(freq_all), 3),
        "all_orders_freq_dist": {int(k): int(v) for k, v in freq_all_dist.items()},
        "delivered_unique_customers": int(len(freq_deliv)),
        "delivered_one_time_customers": int((freq_deliv == 1).sum()),
        "delivered_repeat_customers": int((freq_deliv > 1).sum()),
        "delivered_repeat_rate_pct": round(100.0 * int((freq_deliv > 1).sum()) / len(freq_deliv), 3),
        "delivered_freq_dist": {int(k): int(v) for k, v in freq_deliv_dist.items()},
        "interpurchase_all_orders": _interpurchase(df),
        "interpurchase_delivered": _interpurchase(deliv),
        "customer_location_drift": {
            "multi_order_unique_customers": int(len(multi_order_loc)),
            "customers_with_multiple_zips": int((loc_drift["n_zips"] > 1).sum()),
            "customers_with_multiple_cities_raw": int((loc_drift["n_cities_raw"] > 1).sum()),
            "customers_with_multiple_cities_norm": int((loc_drift["n_cities_norm"] > 1).sum()),
            "customers_with_multiple_states": int((loc_drift["n_states"] > 1).sum()),
        },
        "rfm_snapshot_ref_date": str(ref_date),
        "rfm_delivered_summary": {
            "recency_days": {
                k: round(float(v), 2)
                for k, v in rfm["recency_days"].describe(percentiles=[0.25, 0.5, 0.75, 0.95]).items()
            },
            "frequency_eq_1_pct": round(100.0 * int((rfm["frequency"] == 1).sum()) / len(rfm), 3),
            "monetary_gmv_brl": {
                k: round(float(v), 2)
                for k, v in rfm["monetary_gmv"].describe(percentiles=[0.25, 0.5, 0.75, 0.90, 0.95, 0.99]).items()
            },
            "top_1pct_spend_share_pct": round(top_1pct_share, 2),
            "top_10pct_spend_share_pct": round(top_10pct_share, 2),
            "top_20pct_spend_share_pct": round(top_20pct_share, 2),
        },
        "cohort_month1_avg_retention_pct": round(
            float(cohort_pct.loc[cohort_pct.index <= "2018-07", 1].mean()), 3
        ) if 1 in cohort_pct.columns else 0.0,
        "cohort_max_month1_retention_pct": round(
            float(cohort_pct.loc[cohort_pct.index <= "2018-07", 1].max()), 3
        ) if 1 in cohort_pct.columns else 0.0,
    }
    return summary, cohort_counts, cohort_pct


def analyze_products(tables: dict[str, pd.DataFrame]) -> tuple[dict, pd.DataFrame, pd.DataFrame]:
    """Task 7: Products, null/unmapped categories, Pareto, Market Basket feasibility."""
    products = tables["products"]
    items = tables["order_items"]
    orders = tables["orders"]
    trans = tables["translation"]

    prod_merged = products.merge(trans, on="product_category_name", how="left")
    unmapped_mask = prod_merged["product_category_name"].notna() & prod_merged["product_category_name_english"].isna()
    unmapped_cats = sorted(prod_merged.loc[unmapped_mask, "product_category_name"].unique().tolist())

    # Label English category transparently without mutating raw
    def _cat_label(row: pd.Series) -> str:
        if pd.isna(row["product_category_name"]):
            return "Unknown / Missing"
        if pd.isna(row["product_category_name_english"]):
            return f"Unmapped: {row['product_category_name']}"
        return str(row["product_category_name_english"])

    prod_merged["category_label"] = prod_merged.apply(_cat_label, axis=1)

    items_full = (
        items.merge(orders[["order_id", "order_status"]], on="order_id", how="left")
        .merge(prod_merged[["product_id", "product_category_name", "category_label"]], on="product_id", how="left")
    )
    deliv_items = items_full[items_full["order_status"] == "delivered"].copy()

    # Impact of missing / unmapped categories on delivered orders & GMV
    null_cat_items = deliv_items[deliv_items["product_category_name"].isna()]
    unmap_cat_items = deliv_items[
        deliv_items["product_category_name"].notna()
        & deliv_items["category_label"].str.startswith("Unmapped:")
    ]
    total_deliv_gmv = float(deliv_items["price"].sum())

    # Invalid/zero/null physical dimensions
    dim_cols = ["product_weight_g", "product_length_cm", "product_height_cm", "product_width_cm"]
    dim_issues = {
        f"{c}_null": int(products[c].isna().sum()) for c in dim_cols
    }
    dim_issues.update({f"{c}_le_zero": int((products[c] <= 0).sum()) for c in dim_cols})

    # Category sales & Pareto (delivered GMV)
    cat_sales = deliv_items.groupby("category_label", as_index=False).agg(
        delivered_gmv_brl=("price", "sum"),
        delivered_freight_brl=("freight_value", "sum"),
        order_items=("order_item_id", "count"),
        orders=("order_id", "nunique"),
        products_sold=("product_id", "nunique"),
    ).sort_values("delivered_gmv_brl", ascending=False).reset_index(drop=True)
    cat_sales["gmv_share_pct"] = (100.0 * cat_sales["delivered_gmv_brl"] / total_deliv_gmv).round(3)
    cat_sales["cum_gmv_share_pct"] = cat_sales["gmv_share_pct"].cumsum().round(3)
    cat_sales["delivered_gmv_brl"] = cat_sales["delivered_gmv_brl"].round(2)
    cat_sales["delivered_freight_brl"] = cat_sales["delivered_freight_brl"].round(2)

    cats_for_50 = int((cat_sales["cum_gmv_share_pct"] < 50.0).sum() + 1)
    cats_for_80 = int((cat_sales["cum_gmv_share_pct"] < 80.0).sum() + 1)
    cats_for_90 = int((cat_sales["cum_gmv_share_pct"] < 90.0).sum() + 1)

    # Market Basket Analysis feasibility (all orders with items)
    basket = items_full.groupby("order_id").agg(
        n_items=("order_item_id", "count"),
        n_distinct_products=("product_id", "nunique"),
        n_distinct_categories=("category_label", "nunique"),
        n_distinct_sellers=("seller_id", "nunique"),
    )
    total_orders_with_items = len(basket)

    # Category co-occurrence pairs (orders with >=2 distinct categories)
    from itertools import combinations
    from collections import Counter
    pair_counter: Counter[tuple[str, str]] = Counter()
    multi_cat_orders = items_full[items_full["order_id"].isin(basket[basket["n_distinct_categories"] >= 2].index)]
    for _, grp in multi_cat_orders.groupby("order_id")["category_label"]:
        cats = sorted(set(grp.dropna().tolist()))
        for a, b in combinations(cats, 2):
            pair_counter[(a, b)] += 1
    coocc_df = pd.DataFrame(
        [{"category_a": a, "category_b": b, "order_count": cnt} for (a, b), cnt in pair_counter.most_common(25)]
    )

    unmapped_details = []
    for cat in unmapped_cats:
        p_cnt = int((products["product_category_name"] == cat).sum())
        sub = deliv_items[deliv_items["product_category_name"] == cat]
        unmapped_details.append({
            "product_category_name": cat,
            "product_count": p_cnt,
            "delivered_items": int(len(sub)),
            "delivered_orders": int(sub["order_id"].nunique()),
            "delivered_gmv_brl": round(float(sub["price"].sum()), 2),
        })

    summary = {
        "total_products": int(len(products)),
        "distinct_raw_categories": int(products["product_category_name"].nunique(dropna=True)),
        "null_category_products": int(products["product_category_name"].isna().sum()),
        "null_category_delivered_items": int(len(null_cat_items)),
        "null_category_delivered_orders": int(null_cat_items["order_id"].nunique()),
        "null_category_delivered_gmv_brl": round(float(null_cat_items["price"].sum()), 2),
        "null_category_delivered_gmv_pct": round(100.0 * float(null_cat_items["price"].sum()) / total_deliv_gmv, 3),
        "unmapped_categories_count": len(unmapped_cats),
        "unmapped_categories_details": unmapped_details,
        "unmapped_total_delivered_gmv_brl": round(float(unmap_cat_items["price"].sum()), 2),
        "translation_rows": int(len(trans)),
        "dimension_issues": dim_issues,
        "price_dist_all_items": {
            k: round(float(v), 2)
            for k, v in items["price"].describe(percentiles=[0.01, 0.25, 0.5, 0.75, 0.95, 0.99]).items()
        },
        "freight_dist_all_items": {
            k: round(float(v), 2)
            for k, v in items["freight_value"].describe(percentiles=[0.01, 0.25, 0.5, 0.75, 0.95, 0.99]).items()
        },
        "zero_price_items": int((items["price"] <= 0).sum()),
        "zero_freight_items": int((items["freight_value"] == 0).sum()),
        "pareto": {
            "total_category_labels": int(len(cat_sales)),
            "categories_for_50pct_gmv": cats_for_50,
            "categories_for_80pct_gmv": cats_for_80,
            "categories_for_90pct_gmv": cats_for_90,
            "top_5_categories_gmv_pct": round(float(cat_sales.head(5)["gmv_share_pct"].sum()), 2),
            "top_10_categories_gmv_pct": round(float(cat_sales.head(10)["gmv_share_pct"].sum()), 2),
        },
        "basket_feasibility": {
            "orders_with_items": total_orders_with_items,
            "single_item_orders": int((basket["n_items"] == 1).sum()),
            "single_item_orders_pct": round(100.0 * int((basket["n_items"] == 1).sum()) / total_orders_with_items, 2),
            "multi_item_orders": int((basket["n_items"] > 1).sum()),
            "multi_item_orders_pct": round(100.0 * int((basket["n_items"] > 1).sum()) / total_orders_with_items, 2),
            "multi_distinct_product_orders": int((basket["n_distinct_products"] > 1).sum()),
            "multi_distinct_product_orders_pct": round(100.0 * int((basket["n_distinct_products"] > 1).sum()) / total_orders_with_items, 2),
            "multi_distinct_category_orders": int((basket["n_distinct_categories"] > 1).sum()),
            "multi_distinct_category_orders_pct": round(100.0 * int((basket["n_distinct_categories"] > 1).sum()) / total_orders_with_items, 2),
            "multi_seller_orders": int((basket["n_distinct_sellers"] > 1).sum()),
            "multi_seller_orders_pct": round(100.0 * int((basket["n_distinct_sellers"] > 1).sum()) / total_orders_with_items, 2),
            "top_category_pair": coocc_df.iloc[0].to_dict() if not coocc_df.empty else None,
        },
    }
    return summary, cat_sales, coocc_df


def analyze_payments_and_reconciliation(tables: dict[str, pd.DataFrame]) -> tuple[dict, pd.DataFrame, pd.DataFrame]:
    """Task 8: Payment distributions & order-level reconciliation (separate aggregations!)."""
    orders = tables["orders"]
    items = tables["order_items"]
    payments = tables["payments"]

    ptype = payments.groupby("payment_type", as_index=False).agg(
        payment_rows=("payment_sequential", "count"),
        orders=("order_id", "nunique"),
        total_payment_value_brl=("payment_value", "sum"),
        avg_payment_value_brl=("payment_value", "mean"),
        avg_installments=("payment_installments", "mean"),
    ).sort_values("total_payment_value_brl", ascending=False)
    ptype["share_of_value_pct"] = (100.0 * ptype["total_payment_value_brl"] / payments["payment_value"].sum()).round(2)
    ptype["total_payment_value_brl"] = ptype["total_payment_value_brl"].round(2)
    ptype["avg_payment_value_brl"] = ptype["avg_payment_value_brl"].round(2)
    ptype["avg_installments"] = ptype["avg_installments"].round(2)

    # Order-level separate aggregation
    item_agg = items.groupby("order_id", as_index=False).agg(
        merch_value=("price", "sum"),
        freight_value=("freight_value", "sum"),
        item_rows=("order_item_id", "count"),
    )
    item_agg["gross_order_value"] = item_agg["merch_value"] + item_agg["freight_value"]

    pay_agg = payments.groupby("order_id", as_index=False).agg(
        recorded_payment_value=("payment_value", "sum"),
        payment_rows=("payment_sequential", "count"),
    )

    recon = (
        orders[["order_id", "order_status"]]
        .merge(item_agg, on="order_id", how="left")
        .merge(pay_agg, on="order_id", how="left")
    )
    recon["has_items"] = recon["item_rows"].notna()
    recon["has_payments"] = recon["payment_rows"].notna()
    recon["diff_pay_minus_gross"] = recon["recorded_payment_value"] - recon["gross_order_value"]
    recon["abs_diff"] = recon["diff_pay_minus_gross"].abs()

    def _bucket(row: pd.Series) -> str:
        if not row["has_items"] and not row["has_payments"]:
            return "Missing both items & payments"
        if not row["has_items"]:
            return "Missing items only"
        if not row["has_payments"]:
            return "Missing payments only"
        ad = row["abs_diff"]
        if ad < 0.01:
            return "Exact match (< R$0.01)"
        if ad <= 0.05:
            return "Rounding diff (R$0.01-0.05)"
        if ad <= 1.00:
            return "Minor diff (R$0.05-1.00)"
        if ad <= 10.00:
            return "Moderate diff (R$1.00-10.00)"
        return "Large diff (> R$10.00)"

    recon["recon_bucket"] = recon.apply(_bucket, axis=1)
    bucket_summary = recon["recon_bucket"].value_counts().rename("order_count").reset_index()
    bucket_summary["pct_of_orders"] = (100.0 * bucket_summary["order_count"] / len(recon)).round(4)

    status_recon = recon.groupby("order_status", as_index=False).agg(
        total_orders=("order_id", "count"),
        missing_items=("has_items", lambda s: int((~s).sum())),
        missing_payments=("has_payments", lambda s: int((~s).sum())),
        exact_match=("recon_bucket", lambda s: int((s == "Exact match (< R$0.01)").sum())),
        rounding_diff=("recon_bucket", lambda s: int((s == "Rounding diff (R$0.01-0.05)").sum())),
        diff_gt_005=("abs_diff", lambda s: int((s > 0.05).sum())),
        diff_gt_100=("abs_diff", lambda s: int((s > 1.00).sum())),
        diff_gt_1000=("abs_diff", lambda s: int((s > 10.00).sum())),
        sum_gross_brl=("gross_order_value", lambda s: round(float(s.sum()), 2)),
        sum_payment_brl=("recorded_payment_value", lambda s: round(float(s.sum()), 2)),
    )

    both = recon[recon["has_items"] & recon["has_payments"]]
    deliv_both = both[both["order_status"] == "delivered"]

    zero_pay = payments[payments["payment_value"] == 0]
    neg_pay = payments[payments["payment_value"] < 0]
    zero_inst = payments[payments["payment_installments"] == 0]
    not_def = payments[payments["payment_type"] == "not_defined"]

    summary = {
        "total_payment_rows": int(len(payments)),
        "orders_with_payments": int(payments["order_id"].nunique()),
        "orders_with_multiple_payments": int((pay_agg["payment_rows"] > 1).sum()),
        "max_payments_per_order": int(pay_agg["payment_rows"].max()),
        "zero_payment_rows": int(len(zero_pay)),
        "zero_payment_types": zero_pay["payment_type"].value_counts().to_dict(),
        "negative_payment_rows": int(len(neg_pay)),
        "zero_installment_rows": int(len(zero_inst)),
        "not_defined_payment_rows": int(len(not_def)),
        "payment_value_dist": {
            k: round(float(v), 2)
            for k, v in payments["payment_value"].describe(percentiles=[0.01, 0.25, 0.5, 0.75, 0.95, 0.99]).items()
        },
        "installments_dist": payments["payment_installments"].value_counts().sort_index().to_dict(),
        "reconciliation_buckets": bucket_summary.to_dict(orient="records"),
        "both_present_orders": int(len(both)),
        "both_present_pay_gt_gross_gt_005": int((both["diff_pay_minus_gross"] > 0.05).sum()),
        "both_present_pay_lt_gross_gt_005": int((both["diff_pay_minus_gross"] < -0.05).sum()),
        "both_present_abs_diff_dist": {
            k: round(float(v), 4)
            for k, v in both["abs_diff"].describe(percentiles=[0.5, 0.9, 0.95, 0.99, 0.999]).items()
        },
        "all_orders_sum_merch_brl": round(float(item_agg["merch_value"].sum()), 2),
        "all_orders_sum_freight_brl": round(float(item_agg["freight_value"].sum()), 2),
        "all_orders_sum_gross_brl": round(float(item_agg["gross_order_value"].sum()), 2),
        "all_orders_sum_recorded_payment_brl": round(float(pay_agg["recorded_payment_value"].sum()), 2),
        "all_orders_net_diff_pay_minus_gross_brl": round(
            float(pay_agg["recorded_payment_value"].sum() - item_agg["gross_order_value"].sum()), 2
        ),
        "delivered_sum_gross_brl": round(float(deliv_both["gross_order_value"].sum()), 2),
        "delivered_sum_payment_brl": round(float(deliv_both["recorded_payment_value"].sum()), 2),
        "delivered_net_diff_brl": round(float((deliv_both["recorded_payment_value"] - deliv_both["gross_order_value"]).sum()), 2),
        "delivered_diff_gt_005": int((deliv_both["abs_diff"] > 0.05).sum()),
        "delivered_diff_gt_1000": int((deliv_both["abs_diff"] > 10.00).sum()),
    }
    return summary, ptype, status_recon


def analyze_reviews(tables: dict[str, pd.DataFrame]) -> tuple[dict, pd.DataFrame, pd.DataFrame]:
    """Task 9: Reviews keys, timestamps, score distributions, on-time vs. late association."""
    reviews = tables["reviews"]
    orders = tables["orders"]

    rev_id_dupes = reviews[reviews.duplicated("review_id", keep=False)]
    ord_id_dupes = reviews[reviews.duplicated("order_id", keep=False)]

    # Merge orders for status & delivery comparison (note: descriptive only, not causal)
    merged = reviews.merge(
        orders[[
            "order_id", "order_status", "order_purchase_timestamp",
            "order_delivered_customer_date", "order_estimated_delivery_date",
        ]],
        on="order_id",
        how="left",
    )

    score_dist = reviews["review_score"].value_counts().sort_index().rename("review_count").reset_index()
    score_dist["pct"] = (100.0 * score_dist["review_count"] / len(reviews)).round(2)

    by_status = merged.groupby("order_status", as_index=False).agg(
        review_rows=("review_id", "count"),
        distinct_orders_reviewed=("order_id", "nunique"),
        avg_review_score=("review_score", "mean"),
    )
    by_status["avg_review_score"] = by_status["avg_review_score"].round(3)

    # Timestamp checks
    answer_before_creation = int((reviews["review_answer_timestamp"] < reviews["review_creation_date"]).sum())
    creation_before_purchase = int((merged["review_creation_date"] < merged["order_purchase_timestamp"]).sum())
    deliv_rev = merged[
        (merged["order_status"] == "delivered")
        & merged["order_delivered_customer_date"].notna()
    ].copy()
    creation_before_delivery = int((deliv_rev["review_creation_date"] < deliv_rev["order_delivered_customer_date"]).sum())

    # On-time vs. Late comparison on delivered orders (exact timestamp rule; keep 1 review per order = latest answer for sensitivity check)
    deliv_rev["delay_days"] = (
        deliv_rev["order_delivered_customer_date"] - deliv_rev["order_estimated_delivery_date"]
    ).dt.total_seconds() / 86400.0
    deliv_rev["is_late"] = deliv_rev["delay_days"] > 0

    ontime_scores = deliv_rev[~deliv_rev["is_late"]]["review_score"]
    late_scores = deliv_rev[deliv_rev["is_late"]]["review_score"]
    spearman_r, spearman_p = stats.spearmanr(deliv_rev["delay_days"], deliv_rev["review_score"])
    mwu_stat, mwu_p = stats.mannwhitneyu(ontime_scores, late_scores, alternative="two-sided")

    # Sensitivity: deduplicated to latest review per order
    deliv_dedup = deliv_rev.sort_values("review_answer_timestamp").drop_duplicates("order_id", keep="last")
    spearman_r_dedup, _ = stats.spearmanr(deliv_dedup["delay_days"], deliv_dedup["review_score"])

    reviewed_order_set = set(reviews["order_id"])
    deliv_orders = orders[orders["order_status"] == "delivered"]
    deliv_reviewed = int(deliv_orders["order_id"].isin(reviewed_order_set).sum())

    summary = {
        "total_review_rows": int(len(reviews)),
        "distinct_review_ids": int(reviews["review_id"].nunique()),
        "distinct_order_ids": int(reviews["order_id"].nunique()),
        "composite_key_unique": bool(not reviews.duplicated(["review_id", "order_id"]).any()),
        "missing_review_scores": int(reviews["review_score"].isna().sum()),
        "missing_comment_title": int(reviews["review_comment_title"].isna().sum()),
        "missing_comment_message": int(reviews["review_comment_message"].isna().sum()),
        "avg_review_score_all": round(float(reviews["review_score"].mean()), 3),
        "review_ids_shared_across_multiple_orders": int(rev_id_dupes["review_id"].nunique()),
        "rows_with_shared_review_id": int(len(rev_id_dupes)),
        "orders_with_multiple_reviews": int(ord_id_dupes["order_id"].nunique()),
        "rows_with_multiple_reviews_per_order": int(len(ord_id_dupes)),
        "overall_order_review_coverage_pct": round(100.0 * int(reviews["order_id"].nunique()) / len(orders), 2),
        "delivered_order_review_coverage_pct": round(100.0 * deliv_reviewed / len(deliv_orders), 2),
        "delivered_orders_unreviewed": int(len(deliv_orders) - deliv_reviewed),
        "timestamp_checks": {
            "answer_before_creation": answer_before_creation,
            "creation_before_purchase": creation_before_purchase,
            "creation_before_actual_delivery_delivered_orders": creation_before_delivery,
        },
        "ontime_vs_late_delivered": {
            "ontime_review_rows": int(len(ontime_scores)),
            "ontime_avg_score": round(float(ontime_scores.mean()), 3),
            "ontime_1star_pct": round(100.0 * int((ontime_scores == 1).sum()) / len(ontime_scores), 2),
            "ontime_5star_pct": round(100.0 * int((ontime_scores == 5).sum()) / len(ontime_scores), 2),
            "late_review_rows": int(len(late_scores)),
            "late_avg_score": round(float(late_scores.mean()), 3),
            "late_1star_pct": round(100.0 * int((late_scores == 1).sum()) / len(late_scores), 2),
            "late_5star_pct": round(100.0 * int((late_scores == 5).sum()) / len(late_scores), 2),
            "spearman_delay_vs_score_r": round(float(spearman_r), 4),
            "spearman_p_value": float(spearman_p),
            "spearman_dedup_latest_review_r": round(float(spearman_r_dedup), 4),
            "mann_whitney_u": float(mwu_stat),
            "mann_whitney_p_value": float(mwu_p),
        },
    }
    return summary, score_dist, by_status


def analyze_geolocation(tables: dict[str, pd.DataFrame]) -> dict:
    """Task 10: Geolocation duplicates, coordinate bounds, city/state conflicts, unmatched zips."""
    geo = tables["geolocation"].copy()
    customers = tables["customers"]
    sellers = tables["sellers"]

    geo["city_norm"] = normalize_text_ascii(geo["geolocation_city"])
    cust_zips = set(customers["customer_zip_code_prefix"].dropna())
    sell_zips = set(sellers["seller_zip_code_prefix"].dropna())
    geo_zips = set(geo["geolocation_zip_code_prefix"].dropna())

    missing_cust_zips = cust_zips - geo_zips
    missing_sell_zips = sell_zips - geo_zips

    rows_per_zip = geo.groupby("geolocation_zip_code_prefix").size()
    city_raw_per_zip = geo.groupby("geolocation_zip_code_prefix")["geolocation_city"].nunique()
    city_norm_per_zip = geo.groupby("geolocation_zip_code_prefix")["city_norm"].nunique()
    state_per_zip = geo.groupby("geolocation_zip_code_prefix")["geolocation_state"].nunique()

    oob_mask = (
        (geo["geolocation_lat"] < BRAZIL_LAT_MIN)
        | (geo["geolocation_lat"] > BRAZIL_LAT_MAX)
        | (geo["geolocation_lng"] < BRAZIL_LNG_MIN)
        | (geo["geolocation_lng"] > BRAZIL_LNG_MAX)
    )

    cust_city_raw_n = int(customers["customer_city"].nunique())
    cust_city_norm_n = int(normalize_text_ascii(customers["customer_city"]).nunique())
    geo_city_raw_n = int(geo["geolocation_city"].nunique())
    geo_city_norm_n = int(geo["city_norm"].nunique())
    sell_city_raw_n = int(sellers["seller_city"].nunique())
    sell_city_norm_n = int(normalize_text_ascii(sellers["seller_city"]).nunique())

    # Example city spelling variants (top normalized cities with >1 raw variant)
    variant_examples = (
        geo.groupby("city_norm")["geolocation_city"]
        .unique()
        .loc[lambda s: s.map(len) > 1]
        .head(8)
        .map(lambda arr: sorted(arr.tolist())[:5])
        .to_dict()
    )

    return {
        "total_rows": int(len(geo)),
        "exact_duplicate_rows": int(geo.duplicated(subset=[
            "geolocation_zip_code_prefix", "geolocation_lat", "geolocation_lng",
            "geolocation_city", "geolocation_state"
        ]).sum()),
        "rows_after_exact_dedup": int(len(geo.drop_duplicates(subset=[
            "geolocation_zip_code_prefix", "geolocation_lat", "geolocation_lng",
            "geolocation_city", "geolocation_state"
        ]))),
        "distinct_zip_prefixes": int(len(geo_zips)),
        "geo_zips_with_leading_zero": int(sum(1 for z in geo_zips if str(z).startswith("0"))),
        "customer_zips_with_leading_zero": int(sum(1 for z in cust_zips if str(z).startswith("0"))),
        "seller_zips_with_leading_zero": int(sum(1 for z in sell_zips if str(z).startswith("0"))),
        "rows_per_zip_prefix": {
            "min": int(rows_per_zip.min()),
            "median": float(rows_per_zip.median()),
            "mean": round(float(rows_per_zip.mean()), 2),
            "p95": float(rows_per_zip.quantile(0.95)),
            "max": int(rows_per_zip.max()),
        },
        "zips_with_multiple_cities_raw": int((city_raw_per_zip > 1).sum()),
        "zips_with_multiple_cities_norm": int((city_norm_per_zip > 1).sum()),
        "zips_with_multiple_states": int((state_per_zip > 1).sum()),
        "city_variants": {
            "geo_raw_cities": geo_city_raw_n,
            "geo_norm_cities": geo_city_norm_n,
            "customer_raw_cities": cust_city_raw_n,
            "customer_norm_cities": cust_city_norm_n,
            "seller_raw_cities": sell_city_raw_n,
            "seller_norm_cities": sell_city_norm_n,
            "geo_variant_examples": variant_examples,
        },
        "bbox_used": {
            "lat_min": BRAZIL_LAT_MIN, "lat_max": BRAZIL_LAT_MAX,
            "lng_min": BRAZIL_LNG_MIN, "lng_max": BRAZIL_LNG_MAX,
        },
        "out_of_brazil_coordinate_rows": int(oob_mask.sum()),
        "out_of_brazil_pct": round(100.0 * int(oob_mask.sum()) / len(geo), 4),
        "unmatched_customer_zip_prefixes": int(len(missing_cust_zips)),
        "customer_rows_missing_geo": int(customers["customer_zip_code_prefix"].isin(missing_cust_zips).sum()),
        "unmatched_seller_zip_prefixes": int(len(missing_sell_zips)),
        "seller_rows_missing_geo": int(sellers["seller_zip_code_prefix"].isin(missing_sell_zips).sum()),
    }


def analyze_sellers_and_regions(tables: dict[str, pd.DataFrame]) -> tuple[dict, pd.DataFrame, pd.DataFrame]:
    """Task 11: Sellers, concentration, regional distribution, freight burden, 2020 shipping_limit anomaly."""
    orders = tables["orders"]
    items = tables["order_items"]
    sellers = tables["sellers"]
    customers = tables["customers"]

    cust_orders = orders.merge(customers[["customer_id", "customer_state"]], on="customer_id", how="left")
    cust_orders["customer_region"] = cust_orders["customer_state"].map(STATE_TO_REGION)

    deliv_items = items.merge(
        cust_orders[["order_id", "order_status", "customer_state", "customer_region",
                     "order_purchase_timestamp", "order_delivered_customer_date", "order_estimated_delivery_date"]],
        on="order_id",
        how="left",
    ).merge(sellers[["seller_id", "seller_state"]], on="seller_id", how="left")

    deliv_only = deliv_items[deliv_items["order_status"] == "delivered"].copy()
    deliv_only["freight_ratio"] = np.where(deliv_only["price"] > 0, deliv_only["freight_value"] / deliv_only["price"], np.nan)

    # Seller concentration (delivered GMV)
    seller_perf = deliv_only.groupby(["seller_id", "seller_state"], as_index=False).agg(
        delivered_gmv_brl=("price", "sum"),
        delivered_items=("order_item_id", "count"),
        delivered_orders=("order_id", "nunique"),
    ).sort_values("delivered_gmv_brl", ascending=False).reset_index(drop=True)
    tot_gmv = float(seller_perf["delivered_gmv_brl"].sum())
    n_s = len(seller_perf)

    # Regional order & GMV summary (customer geography, delivered)
    order_item_gmv = deliv_only.groupby("order_id", as_index=False).agg(gmv=("price", "sum"), freight=("freight_value", "sum"))
    deliv_ord = cust_orders[cust_orders["order_status"] == "delivered"].merge(order_item_gmv, on="order_id", how="left")
    deliv_ord["delivery_days"] = (deliv_ord["order_delivered_customer_date"] - deliv_ord["order_purchase_timestamp"]).dt.total_seconds() / 86400.0
    deliv_ord["is_late"] = (
        deliv_ord["order_delivered_customer_date"].notna()
        & (deliv_ord["order_delivered_customer_date"] > deliv_ord["order_estimated_delivery_date"])
    )

    state_summary = deliv_ord.groupby(["customer_state", "customer_region"], as_index=False).agg(
        delivered_orders=("order_id", "count"),
        delivered_gmv_brl=("gmv", "sum"),
        delivered_freight_brl=("freight", "sum"),
        avg_delivery_days=("delivery_days", "mean"),
        late_delivery_pct=("is_late", lambda s: 100.0 * s.mean()),
    ).sort_values("delivered_gmv_brl", ascending=False)
    state_summary["delivered_gmv_brl"] = state_summary["delivered_gmv_brl"].round(2)
    state_summary["delivered_freight_brl"] = state_summary["delivered_freight_brl"].round(2)
    state_summary["avg_delivery_days"] = state_summary["avg_delivery_days"].round(2)
    state_summary["late_delivery_pct"] = state_summary["late_delivery_pct"].round(2)
    state_summary["seller_count"] = state_summary["customer_state"].map(sellers["seller_state"].value_counts()).fillna(0).astype(int)

    # Shipping limit date anomaly deep-dive (> 2019-01-01 OR > 60 days after purchase)
    all_items_ord = items.merge(
        orders[["order_id", "order_status", "order_purchase_timestamp", "order_delivered_customer_date"]],
        on="order_id",
        how="left",
    )
    all_items_ord["limit_gap_days"] = (
        all_items_ord["shipping_limit_date"] - all_items_ord["order_purchase_timestamp"]
    ).dt.total_seconds() / 86400.0

    anom_2019p = all_items_ord[all_items_ord["shipping_limit_date"] >= "2019-01-01"].sort_values("shipping_limit_date", ascending=False)
    anom_gt60 = all_items_ord[all_items_ord["limit_gap_days"] > 60]
    anom_before_purchase = all_items_ord[all_items_ord["shipping_limit_date"] < all_items_ord["order_purchase_timestamp"]]

    summary = {
        "total_sellers": int(len(sellers)),
        "seller_states_count": int(sellers["seller_state"].nunique()),
        "delivered_active_sellers": int(len(seller_perf)),
        "sellers_with_no_delivered_orders": int(len(sellers) - len(seller_perf)),
        "seller_state_counts": sellers["seller_state"].value_counts().to_dict(),
        "customer_states_without_sellers": sorted(set(customers["customer_state"]) - set(sellers["seller_state"])),
        "seller_concentration": {
            "top_1pct_gmv_share_pct": round(100.0 * float(seller_perf.head(max(1, int(0.01 * n_s)))["delivered_gmv_brl"].sum()) / tot_gmv, 2),
            "top_5pct_gmv_share_pct": round(100.0 * float(seller_perf.head(max(1, int(0.05 * n_s)))["delivered_gmv_brl"].sum()) / tot_gmv, 2),
            "top_10pct_gmv_share_pct": round(100.0 * float(seller_perf.head(max(1, int(0.10 * n_s)))["delivered_gmv_brl"].sum()) / tot_gmv, 2),
            "top_20pct_gmv_share_pct": round(100.0 * float(seller_perf.head(max(1, int(0.20 * n_s)))["delivered_gmv_brl"].sum()) / tot_gmv, 2),
        },
        "freight_burden_delivered": {
            "overall_freight_to_gmv_pct": round(100.0 * float(deliv_only["freight_value"].sum()) / tot_gmv, 2),
            "item_freight_ratio_median": round(float(deliv_only["freight_ratio"].median()), 3),
            "item_freight_ratio_p95": round(float(deliv_only["freight_ratio"].quantile(0.95)), 3),
            "items_freight_exceeds_price": int((deliv_only["freight_value"] > deliv_only["price"]).sum()),
            "items_freight_exceeds_price_pct": round(100.0 * int((deliv_only["freight_value"] > deliv_only["price"]).sum()) / len(deliv_only), 2),
        },
        "shipping_limit_anomalies": {
            "records_gte_2019": int(len(anom_2019p)),
            "records_gt_60d_after_purchase": int(len(anom_gt60)),
            "records_before_purchase": int(len(anom_before_purchase)),
            "records_gte_2019_details": [
                {
                    "order_id": r["order_id"],
                    "order_item_id": int(r["order_item_id"]),
                    "seller_id": r["seller_id"],
                    "order_status": r["order_status"],
                    "purchase_ts": str(r["order_purchase_timestamp"]),
                    "shipping_limit_date": str(r["shipping_limit_date"]),
                    "limit_gap_days": round(float(r["limit_gap_days"]), 1),
                    "delivered_ts": str(r["order_delivered_customer_date"]) if pd.notna(r["order_delivered_customer_date"]) else None,
                }
                for _, r in anom_2019p.iterrows()
            ],
        },
    }
    return summary, state_summary, seller_perf


def validate_relationships(tables: dict[str, pd.DataFrame]) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Task 12: Cross-dataset relationship checks, unmatched order audits, naive join fan-out demo."""
    orders = tables["orders"]
    customers = tables["customers"]
    items = tables["order_items"]
    payments = tables["payments"]
    reviews = tables["reviews"]
    products = tables["products"]
    sellers = tables["sellers"]
    geo = tables["geolocation"]
    trans = tables["translation"]

    def _rel(src_name: str, tgt_name: str, src_df: pd.DataFrame, tgt_df: pd.DataFrame, key: str, expected: str) -> dict:
        s_vals = set(src_df[key].dropna())
        t_vals = set(tgt_df[key].dropna())
        unmatched_src = s_vals - t_vals
        unmatched_tgt = t_vals - s_vals
        s_max = int(src_df[key].value_counts().max()) if len(src_df) else 0
        t_max = int(tgt_df[key].value_counts().max()) if len(tgt_df) else 0
        obs = f"{'N' if s_max > 1 else '1'} : {'N' if t_max > 1 else '1'}"
        return {
            "source_table": src_name,
            "target_table": tgt_name,
            "join_key": key,
            "expected_cardinality": expected,
            "observed_cardinality": obs,
            "source_null_keys": int(src_df[key].isna().sum()),
            "target_null_keys": int(tgt_df[key].isna().sum()),
            "orphan_keys_in_source": int(len(unmatched_src)),
            "unmatched_keys_in_target": int(len(unmatched_tgt)),
            "source_max_duplicity": s_max,
            "target_max_duplicity": t_max,
        }

    rels = [
        _rel("orders", "customers", orders, customers, "customer_id", "1 : 1"),
        _rel("order_items", "orders", items, orders, "order_id", "N : 1"),
        _rel("payments", "orders", payments, orders, "order_id", "N : 1"),
        _rel("reviews", "orders", reviews, orders, "order_id", "N : 1"),
        _rel("order_items", "products", items, products, "product_id", "N : 1"),
        _rel("order_items", "sellers", items, sellers, "seller_id", "N : 1"),
        _rel("products", "translation", products, trans, "product_category_name", "N : 1"),
    ]
    # Zip relationships (different column names)
    for ename, edf, ekey in [("customers", customers, "customer_zip_code_prefix"), ("sellers", sellers, "seller_zip_code_prefix")]:
        sv = set(edf[ekey].dropna())
        tv = set(geo["geolocation_zip_code_prefix"].dropna())
        rels.append({
            "source_table": ename,
            "target_table": "geolocation",
            "join_key": f"{ekey} -> geolocation_zip_code_prefix",
            "expected_cardinality": "N : M (raw)",
            "observed_cardinality": "N : M",
            "source_null_keys": int(edf[ekey].isna().sum()),
            "target_null_keys": int(geo["geolocation_zip_code_prefix"].isna().sum()),
            "orphan_keys_in_source": int(len(sv - tv)),
            "unmatched_keys_in_target": int(len(tv - sv)),
            "source_max_duplicity": int(edf[ekey].value_counts().max()),
            "target_max_duplicity": int(geo["geolocation_zip_code_prefix"].value_counts().max()),
        })
    rel_df = pd.DataFrame(rels)

    # Audit exact unmatched orders by status
    no_items = orders[~orders["order_id"].isin(set(items["order_id"]))]
    no_pay = orders[~orders["order_id"].isin(set(payments["order_id"]))]
    no_rev = orders[~orders["order_id"].isin(set(reviews["order_id"]))]

    unmatched_audit = {
        "orders_without_items_count": int(len(no_items)),
        "orders_without_items_by_status": no_items["order_status"].value_counts().to_dict(),
        "orders_without_payments_count": int(len(no_pay)),
        "orders_without_payments_details": no_pay[["order_id", "order_status", "order_purchase_timestamp"]].astype(str).to_dict(orient="records"),
        "orders_without_reviews_count": int(len(no_rev)),
        "orders_without_reviews_by_status": no_rev["order_status"].value_counts().to_dict(),
    }

    # Controlled naive-join fan-out demonstration (ALL orders, never written back)
    true_orders = int(orders["order_id"].nunique())
    true_price = float(items["price"].sum())
    true_freight = float(items["freight_value"].sum())
    true_payment = float(payments["payment_value"].sum())

    naive = (
        orders[["order_id"]]
        .merge(items[["order_id", "price", "freight_value"]], on="order_id", how="left")
        .merge(payments[["order_id", "payment_value"]], on="order_id", how="left")
        .merge(reviews[["order_id", "review_score"]], on="order_id", how="left")
    )
    naive_rows = int(len(naive))
    naive_price = float(naive["price"].sum())
    naive_freight = float(naive["freight_value"].sum())
    naive_payment = float(naive["payment_value"].sum())

    fanout_df = pd.DataFrame([
        {
            "metric": "Row Count",
            "true_single_grain_value": int(len(orders)),
            "naive_joined_value": naive_rows,
            "inflation_amount": naive_rows - int(len(orders)),
            "inflation_pct": round(100.0 * (naive_rows - len(orders)) / len(orders), 2),
        },
        {
            "metric": "Merchandise Price (BRL)",
            "true_single_grain_value": round(true_price, 2),
            "naive_joined_value": round(naive_price, 2),
            "inflation_amount": round(naive_price - true_price, 2),
            "inflation_pct": round(100.0 * (naive_price - true_price) / true_price, 2),
        },
        {
            "metric": "Freight Value (BRL)",
            "true_single_grain_value": round(true_freight, 2),
            "naive_joined_value": round(naive_freight, 2),
            "inflation_amount": round(naive_freight - true_freight, 2),
            "inflation_pct": round(100.0 * (naive_freight - true_freight) / true_freight, 2),
        },
        {
            "metric": "Recorded Payment Value (BRL)",
            "true_single_grain_value": round(true_payment, 2),
            "naive_joined_value": round(naive_payment, 2),
            "inflation_amount": round(naive_payment - true_payment, 2),
            "inflation_pct": round(100.0 * (naive_payment - true_payment) / true_payment, 2),
        },
        {
            "metric": "Distinct order_id",
            "true_single_grain_value": true_orders,
            "naive_joined_value": int(naive["order_id"].nunique()),
            "inflation_amount": 0,
            "inflation_pct": 0.0,
        },
    ])
    return rel_df, fanout_df, unmatched_audit


def build_issue_register(
    tables: dict[str, pd.DataFrame],
    ord_sum: dict,
    temp_sum: dict,
    cust_sum: dict,
    prod_sum: dict,
    pay_sum: dict,
    rev_sum: dict,
    geo_sum: dict,
    sel_sum: dict,
    unmatched_audit: dict,
) -> pd.DataFrame:
    """Task 13: Complete Data Quality Issue Register derived strictly from verified Phase 2 outputs."""
    issues = [
        ("DQ-001", "olist_geolocation_dataset", "all columns",
         "Exact duplicate geolocation rows across zip, lat, lng, city, and state",
         geo_sum["exact_duplicate_rows"], "High",
         "Inflates storage and causes N:M row multiplication on naive zip joins",
         "Deduplicate"),
        ("DQ-002", "olist_geolocation_dataset", "geolocation_zip_code_prefix",
         "Non-unique zip-code prefix (multiple coordinate points per prefix across 1,000,163 rows for 19,015 prefixes)",
         geo_sum["rows_after_exact_dedup"] - geo_sum["distinct_zip_prefixes"], "Critical",
         "Joining raw geolocation multiplies customer/seller/order rows massively",
         "Deduplicate"),
        ("DQ-003", "olist_geolocation_dataset", "geolocation_lat / lng",
         "Coordinates falling outside Brazil bounding box (lat -34.0..5.5, lng -74.5..-32.0)",
         geo_sum["out_of_brazil_coordinate_rows"], "Medium",
         "Distorts centroids and map visuals if included in mean/median coordinates",
         "Flag"),
        ("DQ-004", "olist_geolocation_dataset", "geolocation_city / state",
         f"City spelling/accent variants ({geo_sum['city_variants']['geo_raw_cities']} raw vs. {geo_sum['city_variants']['geo_norm_cities']} normalized) and conflicting state/city within zip prefixes",
         geo_sum["zips_with_multiple_cities_raw"], "Medium",
         "Splits city-level aggregations and confuses regional dashboards",
         "Standardize"),
        ("DQ-005", "customers / sellers / geolocation", "*_zip_code_prefix",
         "Numeric CSV inference strips leading zeros from 5-digit Brazilian CEP prefixes",
         geo_sum["customer_zips_with_leading_zero"] + geo_sum["seller_zips_with_leading_zero"], "High",
         "Breaks string-based joins and misformats postal codes (e.g., 01037 -> 1037)",
         "Standardize"),
        ("DQ-006", "customers / sellers vs. geolocation", "zip_code_prefix",
         "Customer and seller zip prefixes absent from geolocation lookup table",
         geo_sum["customer_rows_missing_geo"] + geo_sum["seller_rows_missing_geo"], "Low",
         "Missing map lat/lng coordinates for small subset of customers/sellers",
         "Retain as unknown"),
        ("DQ-007", "olist_orders_dataset vs. olist_customers_dataset", "customer_id vs. customer_unique_id",
         "Order-specific customer_id (99,441 unique) vs. persistent customer_unique_id (96,096 unique)",
         cust_sum["total_customer_id"] - cust_sum["total_customer_unique_id"], "Critical",
         "Using customer_id yields false 0% repeat rate and breaks RFM/cohorts",
         "Standardize"),
        ("DQ-008", "olist_orders_dataset", "order_purchase_timestamp",
         "Incomplete/sparse boundary months and missing calendar month (2016-11) within 2016-09 to 2018-10 span",
         sum(m["total_orders"] for m in temp_sum["incomplete_or_sparse_months"]), "High",
         "Distorts MoM/YoY growth rates and seasonal forecasting if unfiltered",
         "Exclude from specific calculations"),
        ("DQ-009", "olist_orders_dataset", "order_delivered_customer_date",
         "Delivered-status orders missing actual customer delivery timestamp",
         ord_sum["chronological_anomalies"]["delivered_missing_delivered_date"], "Medium",
         "Prevents delivery duration and on-time SLA computation for these orders",
         "Exclude from specific calculations"),
        ("DQ-010", "olist_orders_dataset", "order_approved_at / carrier / delivered",
         "Inverted timestamp sequences (carrier before approved, delivery before carrier, delivery < purchase)",
         ord_sum["chronological_anomalies"]["carrier_before_approved"] + ord_sum["chronological_anomalies"]["delivery_before_carrier"], "Medium",
         "Produces negative dispatch/transit durations if left unflagged",
         "Flag"),
        ("DQ-011", "olist_orders_dataset", "order_approved_at / carrier / delivered",
         "Missing lifecycle timestamps on non-delivered orders (canceled, unavailable, shipped, processing, etc.)",
         int(tables["orders"][tables["orders"]["order_status"] != "delivered"]["order_delivered_customer_date"].isna().sum()),
         "Valid business exception",
         "Legitimate lifecycle states; must NOT be imputed or deleted",
         "Preserve"),
        ("DQ-012", "olist_orders_dataset", "order_delivered_customer_date",
         "Extreme long delivery durations (>60 days) on delivered orders",
         ord_sum["delivery_outliers"]["gt_60_days"], "Low",
         "Skews mean delivery duration strongly above median",
         "Flag"),
        ("DQ-013", "olist_order_items_dataset", "shipping_limit_date",
         "Far-future shipping_limit_date records in 2019–2020 (max 2020-04-09)",
         sel_sum["shipping_limit_anomalies"]["records_gte_2019"], "Medium",
         "Distorts seller dispatch-compliance SLA metrics if included raw",
         "Flag"),
        ("DQ-014", "olist_products_dataset", "product_name_lenght / product_description_lenght",
         "Misspelled column names ('lenght' instead of 'length') in raw schema",
         len(tables["products"]), "Low",
         "Minor schema hygiene/readability friction downstream",
         "Standardize"),
        ("DQ-015", "olist_products_dataset", "product_category_name + text/photo cols",
         "Null product_category_name (and paired metadata nulls) impacting delivered GMV",
         prod_sum["null_category_products"], "Medium",
         f"Affects {prod_sum['null_category_delivered_orders']} delivered orders ({prod_sum['null_category_delivered_gmv_pct']}% of GMV)",
         "Retain as unknown"),
        ("DQ-016", "olist_products_dataset vs. translation", "product_category_name",
         "2 Portuguese categories present in products but missing from translation lookup",
         sum(d["product_count"] for d in prod_sum["unmapped_categories_details"]), "Low",
         "Silent INNER JOIN would drop real delivered products/GMV",
         "Correct using reliable evidence"),
        ("DQ-017", "product_category_name_translation", "file encoding",
         "UTF-8 BOM (utf-8-sig) prefix on header line",
         len(tables["translation"]), "Low",
         "Can break column-name lookup if read as plain utf-8",
         "Standardize"),
        ("DQ-018", "olist_products_dataset", "weight/length/height/width",
         "Missing or zero physical product dimensions/weight",
         sum(v for k, v in prod_sum["dimension_issues"].items()), "Low",
         "Affects only optional freight-vs-weight analysis",
         "Retain as unknown"),
        ("DQ-019", "olist_order_reviews_dataset", "review_id / order_id",
         "Neither review_id nor order_id is unique alone (composite (review_id, order_id) IS unique)",
         rev_sum["rows_with_shared_review_id"] + rev_sum["rows_with_multiple_reviews_per_order"], "High",
         "Causes fan-out duplication on naive 1:1 order joins or PK violations",
         "Preserve"),
        ("DQ-020", "olist_order_reviews_dataset", "review_creation_date",
         "Review survey created before actual delivery date (triggered by estimated delivery date)",
         rev_sum["timestamp_checks"]["creation_before_actual_delivery_delivered_orders"], "Valid business exception",
         "Expected Olist survey workflow; explains early 1-star complaints",
         "Preserve"),
        ("DQ-021", "olist_order_payments_dataset", "payment_type / payment_value / installments",
         "not_defined payment_type, zero payment_value rows, and zero payment_installments rows",
         pay_sum["not_defined_payment_rows"] + pay_sum["zero_payment_rows"] + pay_sum["zero_installment_rows"], "Low",
         "Edge-case canceled/voucher records affecting average payment/installment stats",
         "Flag"),
        ("DQ-022", "olist_order_items vs. payments", "order_id totals",
         "Orders with |SUM(payment_value) - SUM(price + freight_value)| > R$0.05 (both tables present)",
         pay_sum["both_present_pay_gt_gross_gt_005"] + pay_sum["both_present_pay_lt_gross_gt_005"], "Medium",
         "Confirms recorded payments include adjustments/interest/vouchers and differ from item GMV+freight",
         "Preserve"),
        ("DQ-023", "olist_orders vs. order_items", "order_id",
         "Orders present in orders table with zero matching rows in order_items",
         unmatched_audit["orders_without_items_count"], "Valid business exception",
         "Primarily canceled/unavailable orders; must use LEFT JOIN from orders",
         "Preserve"),
        ("DQ-024", "olist_orders vs. payments", "order_id",
         "Single order with zero matching rows in order_payments",
         unmatched_audit["orders_without_payments_count"], "Low",
         "Legacy/test delivered order without recorded payment row",
         "Flag"),
        ("DQ-025", "olist_orders vs. reviews", "order_id",
         "Orders without any submitted customer review row",
         unmatched_audit["orders_without_reviews_count"], "Valid business exception",
         "Non-response gap; creates potential response bias in satisfaction KPIs",
         "Preserve"),
        ("DQ-026", "olist_customers_dataset", "customer_unique_id location",
         "Persistent customers with multiple zip prefixes/cities/states across orders",
         cust_sum["customer_location_drift"]["customers_with_multiple_zips"], "Medium",
         "Affects dim_customers grain decision (order-level vs. SCD/latest address)",
         "Require further investigation"),
    ]
    return pd.DataFrame(issues, columns=[
        "issue_id", "dataset", "column", "issue_description",
        "affected_records", "severity", "business_impact", "recommended_treatment",
    ])


def generate_figures(
    tables: dict[str, pd.DataFrame],
    col_prof: pd.DataFrame,
    status_df: pd.DataFrame,
    monthly: pd.DataFrame,
    cat_sales: pd.DataFrame,
    ptype: pd.DataFrame,
    score_dist: pd.DataFrame,
    state_summary: pd.DataFrame,
    pay_sum: dict,
    rev_sum: dict,
    cust_sum: dict,
    ord_sum: dict,
) -> list[str]:
    """Task 14: Generate all 14 exploratory visualizations with titles, axes, units, filters."""
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    saved = []

    def _save(name: str) -> None:
        out = FIGURE_DIR / name
        plt.savefig(out)
        plt.close()
        saved.append(name)

    # 1. Missing value distributions
    miss = col_prof[col_prof["null_count"] > 0].sort_values("null_pct", ascending=True).copy()
    miss["label"] = miss["dataset"] + "." + miss["column"]
    fig, ax = plt.subplots(figsize=(10, 6))
    ax.barh(miss["label"], miss["null_pct"], color=PRIMARY_COLOR)
    ax.set_xlabel("Missing Values (%)")
    ax.set_title("1. Missing Value Percentage by Column (Columns with Nulls > 0%)")
    ax.xaxis.set_major_formatter(mtick.PercentFormatter())
    for i, (pct, cnt) in enumerate(zip(miss["null_pct"], miss["null_count"])):
        ax.text(pct + 0.8, i, f"{pct:.2f}% ({cnt:,})", va="center", fontsize=8)
    ax.set_xlim(0, max(miss["null_pct"]) * 1.25)
    fig.text(0.01, -0.02, "Filter: All 9 raw Olist tables; 0%-null columns omitted for readability.", fontsize=8, color=MUTED_COLOR)
    _save("01_missing_values.png")

    # 2. Order status distribution
    fig, ax = plt.subplots(figsize=(9, 4.8))
    st = status_df.sort_values("order_count", ascending=True)
    colors = [TEAL_COLOR if s == "delivered" else (WARN_COLOR if s in ("canceled", "unavailable") else MUTED_COLOR) for s in st["order_status"]]
    ax.barh(st["order_status"], st["order_count"], color=colors)
    ax.set_xlabel("Number of Orders")
    ax.set_title("2. Order Status Distribution (All 99,441 Raw Orders)")
    for i, (cnt, pct) in enumerate(zip(st["order_count"], st["pct_of_orders"])):
        ax.text(cnt + 800, i, f"{cnt:,} ({pct:.2f}%)", va="center", fontsize=8.5)
    ax.set_xlim(0, st["order_count"].max() * 1.22)
    fig.text(0.01, -0.02, "Filter: Unfiltered orders table (canceled & unavailable shown separately).", fontsize=8, color=MUTED_COLOR)
    _save("02_order_status_distribution.png")

    # 3. Monthly order trends (highlight incomplete boundary months)
    fig, ax = plt.subplots(figsize=(11, 4.8))
    x = np.arange(len(monthly))
    is_complete = monthly["day_coverage_pct"] >= 95.0
    ax.bar(x[is_complete], monthly.loc[is_complete, "total_orders"], color=PRIMARY_COLOR, label="Complete Month (≥95% active days)")
    ax.bar(x[~is_complete], monthly.loc[~is_complete, "total_orders"], color="#E69F00", alpha=0.85, label="Incomplete / Boundary Month")
    ax.plot(x, monthly["delivered_orders"], color=TEAL_COLOR, marker="o", linewidth=1.8, markersize=4, label="Delivered Orders")
    ax.set_xticks(x)
    ax.set_xticklabels(monthly["year_month"], rotation=45, ha="right", fontsize=8.5)
    ax.set_ylabel("Orders (Count)")
    ax.set_title("3. Monthly Order Volume Trend (2016-09 to 2018-10; Note Missing 2016-11)")
    ax.legend(frameon=True)
    fig.text(0.01, -0.04, "Note: 2016-11 has 0 recorded orders; amber bars indicate partial-month boundary coverage.", fontsize=8, color=MUTED_COLOR)
    _save("03_monthly_order_trends.png")

    # 4. Monthly GMV trends (delivered excl. freight)
    fig, ax = plt.subplots(figsize=(11, 4.8))
    gmv_k = monthly["delivered_gmv_brl"] / 1000.0
    ax.bar(x[is_complete], gmv_k[is_complete], color=TEAL_COLOR, label="Complete Month")
    ax.bar(x[~is_complete], gmv_k[~is_complete], color="#E69F00", alpha=0.85, label="Incomplete / Boundary Month")
    ax.set_xticks(x)
    ax.set_xticklabels(monthly["year_month"], rotation=45, ha="right", fontsize=8.5)
    ax.set_ylabel("Delivered Merchandise GMV (BRL, Thousands)")
    ax.set_title("4. Monthly Delivered Merchandise GMV Trend (Excl. Freight, BRL)")
    ax.legend(frameon=True)
    fig.text(0.01, -0.04, "Filter: Delivered orders only; GMV = SUM(order_items.price), excluding freight_value.", fontsize=8, color=MUTED_COLOR)
    _save("04_monthly_gmv_trends.png")

    # 5. Customer purchase frequency distribution (delivered)
    fd = cust_sum["delivered_freq_dist"]
    labels = ["1", "2", "3", "4+"]
    vals = [
        fd.get(1, 0),
        fd.get(2, 0),
        fd.get(3, 0),
        sum(v for k, v in fd.items() if k >= 4),
    ]
    total_dc = sum(vals)
    fig, ax = plt.subplots(figsize=(8.5, 4.6))
    bars = ax.bar(labels, vals, color=[PRIMARY_COLOR, ACCENT_COLOR, ACCENT_COLOR, ACCENT_COLOR])
    ax.set_xlabel("Delivered Orders per Unique Customer (customer_unique_id)")
    ax.set_ylabel("Unique Customers (Count)")
    ax.set_title("5. Customer Purchase Frequency Distribution (Delivered Orders)")
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, v + 1200, f"{v:,}\n({100*v/total_dc:.2f}%)", ha="center", fontsize=8.5)
    ax.set_ylim(0, max(vals) * 1.18)
    fig.text(0.01, -0.03, "Filter: Delivered orders grouped by persistent customer_unique_id (not order-level customer_id).", fontsize=8, color=MUTED_COLOR)
    _save("05_customer_purchase_frequency.png")

    # 6. Customer spending distribution (delivered GMV, log-friendly visual capped at p99 + note)
    items_agg = tables["order_items"].groupby("order_id")["price"].sum()
    deliv = tables["orders"][tables["orders"]["order_status"] == "delivered"][["order_id", "customer_id"]].merge(
        tables["customers"][["customer_id", "customer_unique_id"]], on="customer_id", how="left"
    )
    deliv["gmv"] = deliv["order_id"].map(items_agg).fillna(0.0)
    cust_spend = deliv.groupby("customer_unique_id")["gmv"].sum()
    p99 = float(cust_spend.quantile(0.99))
    fig, ax = plt.subplots(figsize=(9.5, 4.6))
    ax.hist(cust_spend[cust_spend <= p99], bins=50, color=PRIMARY_COLOR, edgecolor="white")
    ax.axvline(cust_spend.median(), color=ACCENT_COLOR, linestyle="--", linewidth=1.8, label=f"Median: R${cust_spend.median():.2f}")
    ax.axvline(cust_spend.mean(), color=WARN_COLOR, linestyle=":", linewidth=1.8, label=f"Mean: R${cust_spend.mean():.2f}")
    ax.set_xlabel("Observed-Period Merchandise Spend per Customer (BRL)")
    ax.set_ylabel("Unique Customers (Count)")
    ax.set_title("6. Observed Customer Spending Distribution (Delivered GMV, <= 99th Percentile)")
    ax.legend(frameon=True)
    fig.text(0.01, -0.03, f"Filter: Delivered orders, 0 to P99 (R${p99:.2f}); max spend R${cust_spend.max():,.2f} omitted from axis for readability.", fontsize=8, color=MUTED_COLOR)
    _save("06_customer_spending_distribution.png")

    # 7. Category-wise sales (Top 15)
    top15 = cat_sales.head(15).iloc[::-1]
    fig, ax = plt.subplots(figsize=(10, 6))
    ax.barh(top15["category_label"], top15["delivered_gmv_brl"] / 1e6, color=TEAL_COLOR)
    ax.set_xlabel("Delivered Merchandise GMV (BRL, Millions)")
    ax.set_title("7. Top 15 Product Categories by Delivered GMV (BRL)")
    for i, (val, pct) in enumerate(zip(top15["delivered_gmv_brl"], top15["gmv_share_pct"])):
        ax.text(val / 1e6 + 0.02, i, f"R${val/1e6:.2f}M ({pct:.1f}%)", va="center", fontsize=8)
    ax.set_xlim(0, top15["delivered_gmv_brl"].max() / 1e6 * 1.25)
    fig.text(0.01, -0.02, "Filter: Delivered orders; 'Unknown / Missing' & unmapped categories retained transparently.", fontsize=8, color=MUTED_COLOR)
    _save("07_category_sales_top15.png")

    # 8. Pareto chart (Top 25 categories + cumulative %)
    top25 = cat_sales.head(25)
    fig, ax1 = plt.subplots(figsize=(11.5, 5.2))
    xp = np.arange(len(top25))
    ax1.bar(xp, top25["delivered_gmv_brl"] / 1e6, color=PRIMARY_COLOR, alpha=0.88, label="Category GMV (BRL M)")
    ax1.set_xticks(xp)
    ax1.set_xticklabels(top25["category_label"], rotation=55, ha="right", fontsize=7.8)
    ax1.set_ylabel("Delivered GMV (BRL, Millions)")
    ax2 = ax1.twinx()
    ax2.plot(xp, top25["cum_gmv_share_pct"], color=ACCENT_COLOR, marker="o", markersize=3.5, linewidth=2, label="Cumulative GMV %")
    ax2.axhline(80, color=WARN_COLOR, linestyle="--", linewidth=1.2, label="80% Threshold")
    ax2.set_ylabel("Cumulative GMV Share (%)")
    ax2.set_ylim(0, 105)
    ax2.yaxis.set_major_formatter(mtick.PercentFormatter())
    ax1.set_title("8. Category Sales Pareto Chart (Top 25 of 74 Category Labels)")
    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc="center right", frameon=True)
    fig.subplots_adjust(bottom=0.28)
    fig.text(0.01, -0.18, "Filter: Delivered orders; 80% of GMV is reached within top 18 categories (see summary table).", fontsize=8, color=MUTED_COLOR)
    _save("08_category_pareto.png")

    # 9. Payment method distribution
    fig, ax = plt.subplots(figsize=(8.8, 4.6))
    pt = ptype.sort_values("total_payment_value_brl", ascending=True)
    ax.barh(pt["payment_type"], pt["total_payment_value_brl"] / 1e6, color=PRIMARY_COLOR)
    ax.set_xlabel("Total Recorded Payment Value (BRL, Millions)")
    ax.set_title("9. Payment Method Distribution by Recorded Payment Value (BRL)")
    for i, (v, pct, rows) in enumerate(zip(pt["total_payment_value_brl"], pt["share_of_value_pct"], pt["payment_rows"])):
        ax.text(v / 1e6 + 0.15, i, f"R${v/1e6:.2f}M ({pct:.1f}%, {rows:,} rows)", va="center", fontsize=8)
    ax.set_xlim(0, pt["total_payment_value_brl"].max() / 1e6 * 1.35)
    fig.text(0.01, -0.03, "Filter: All payment records (separate from order_items GMV; not confirmed net cash settlement).", fontsize=8, color=MUTED_COLOR)
    _save("09_payment_method_distribution.png")

    # 10. Delivery duration distribution (delivered, capped at p99)
    deliv_ord = tables["orders"][
        (tables["orders"]["order_status"] == "delivered")
        & tables["orders"]["order_delivered_customer_date"].notna()
    ].copy()
    deliv_ord["days"] = (deliv_ord["order_delivered_customer_date"] - deliv_ord["order_purchase_timestamp"]).dt.total_seconds() / 86400.0
    p99_d = float(deliv_ord["days"].quantile(0.99))
    fig, ax = plt.subplots(figsize=(9.5, 4.6))
    ax.hist(deliv_ord.loc[deliv_ord["days"] <= p99_d, "days"], bins=50, color=TEAL_COLOR, edgecolor="white")
    ax.axvline(deliv_ord["days"].median(), color=ACCENT_COLOR, linestyle="--", linewidth=1.8, label=f"Median: {deliv_ord['days'].median():.1f} days")
    ax.axvline(deliv_ord["days"].mean(), color=WARN_COLOR, linestyle=":", linewidth=1.8, label=f"Mean: {deliv_ord['days'].mean():.1f} days")
    ax.set_xlabel("Delivery Duration from Purchase to Customer Delivery (Days)")
    ax.set_ylabel("Delivered Orders (Count)")
    ax.set_title("10. Delivery Duration Distribution (Delivered Orders, <= 99th Percentile)")
    ax.legend(frameon=True)
    fig.text(0.01, -0.03, f"Filter: Delivered orders with valid delivery timestamp (<= P99 = {p99_d:.1f} days; max = {deliv_ord['days'].max():.1f} days).", fontsize=8, color=MUTED_COLOR)
    _save("10_delivery_duration_distribution.png")

    # 11. Review score distribution
    fig, ax = plt.subplots(figsize=(8.2, 4.6))
    score_colors = ["#C0392B", "#E67E22", "#F1C40F", "#52BE80", "#1B9E77"]
    bars = ax.bar(score_dist["review_score"].astype(str), score_dist["review_count"], color=score_colors)
    ax.set_xlabel("Review Score (1 = Lowest, 5 = Highest)")
    ax.set_ylabel("Review Records (Count)")
    ax.set_title("11. Customer Review Score Distribution (All 99,224 Review Records)")
    for b, v, pct in zip(bars, score_dist["review_count"], score_dist["pct"]):
        ax.text(b.get_x() + b.get_width() / 2, v + 900, f"{v:,}\n({pct:.1f}%)", ha="center", fontsize=8.5)
    ax.set_ylim(0, score_dist["review_count"].max() * 1.18)
    fig.text(0.01, -0.03, "Filter: All rows in olist_order_reviews_dataset.csv (composite key: review_id + order_id).", fontsize=8, color=MUTED_COLOR)
    _save("11_review_score_distribution.png")

    # 12. Late vs On-time delivery review comparison
    rv = tables["reviews"].merge(
        tables["orders"][["order_id", "order_status", "order_delivered_customer_date", "order_estimated_delivery_date"]],
        on="order_id", how="left"
    )
    rv = rv[(rv["order_status"] == "delivered") & rv["order_delivered_customer_date"].notna()].copy()
    rv["timing"] = np.where(rv["order_delivered_customer_date"] > rv["order_estimated_delivery_date"], "Late Delivery", "On-Time / Early")
    ct = pd.crosstab(rv["timing"], rv["review_score"], normalize="index") * 100.0
    fig, ax = plt.subplots(figsize=(9, 4.8))
    ct.plot(kind="bar", ax=ax, color=score_colors, width=0.65)
    ax.set_ylabel("Share of Reviews Within Group (%)")
    ax.set_xlabel("Delivery Timeliness vs. Estimated Date")
    ax.set_xticklabels(ax.get_xticklabels(), rotation=0)
    ax.yaxis.set_major_formatter(mtick.PercentFormatter())
    ax.set_title("12. Review Score Mix: On-Time vs. Late Delivered Orders (Association Only)")
    ax.legend(title="Review Score", ncol=5, loc="upper center", bbox_to_anchor=(0.5, 1.02))
    fig.text(0.01, -0.03, f"Filter: Delivered orders with review & delivery date. Mean: On-Time {rev_sum['ontime_vs_late_delivered']['ontime_avg_score']:.2f} vs. Late {rev_sum['ontime_vs_late_delivered']['late_avg_score']:.2f} (correlation ≠ causation).", fontsize=8, color=MUTED_COLOR)
    _save("12_review_ontime_vs_late.png")

    # 13. Regional order distribution (States & Macro-regions)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.5, 5.2), gridspec_kw={"width_ratios": [1.5, 1]})
    st15 = state_summary.head(15).iloc[::-1]
    ax1.barh(st15["customer_state"], st15["delivered_orders"], color=PRIMARY_COLOR)
    ax1.set_xlabel("Delivered Orders (Count)")
    ax1.set_title("Top 15 Customer States")
    for i, v in enumerate(st15["delivered_orders"]):
        ax1.text(v + 400, i, f"{v:,}", va="center", fontsize=8)
    ax1.set_xlim(0, st15["delivered_orders"].max() * 1.18)

    reg = state_summary.groupby("customer_region", as_index=False)["delivered_orders"].sum().sort_values("delivered_orders", ascending=True)
    ax2.barh(reg["customer_region"], reg["delivered_orders"], color=TEAL_COLOR)
    ax2.set_xlabel("Delivered Orders (Count)")
    ax2.set_title("By Brazilian Macro-Region")
    tot_o = reg["delivered_orders"].sum()
    for i, v in enumerate(reg["delivered_orders"]):
        ax2.text(v + 500, i, f"{v:,} ({100*v/tot_o:.1f}%)", va="center", fontsize=8)
    ax2.set_xlim(0, reg["delivered_orders"].max() * 1.32)
    fig.suptitle("13. Regional Delivered Order Distribution (Customer Geography)", fontsize=13, fontweight="bold", y=1.02)
    fig.text(0.01, -0.02, "Filter: Delivered orders mapped by customer_state into 5 official IBGE macro-regions.", fontsize=8, color=MUTED_COLOR)
    _save("13_regional_order_distribution.png")

    # 14. Order-level payment reconciliation discrepancy buckets
    bs = pd.DataFrame(pay_sum["reconciliation_buckets"])
    order_buckets = [
        "Exact match (< R$0.01)",
        "Rounding diff (R$0.01-0.05)",
        "Minor diff (R$0.05-1.00)",
        "Moderate diff (R$1.00-10.00)",
        "Large diff (> R$10.00)",
        "Missing items only",
        "Missing payments only",
        "Missing both items & payments",
    ]
    bs["recon_bucket"] = pd.Categorical(bs["recon_bucket"], categories=order_buckets, ordered=True)
    bs = bs.sort_values("recon_bucket").dropna(subset=["recon_bucket"])
    fig, ax = plt.subplots(figsize=(10, 5.0))
    bcolors = [TEAL_COLOR if "Exact" in b or "Rounding" in b else (WARN_COLOR if "Large" in b or "Missing" in b else ACCENT_COLOR) for b in bs["recon_bucket"]]
    ax.barh(bs["recon_bucket"].astype(str), bs["order_count"], color=bcolors)
    ax.set_xscale("log")
    ax.set_xlabel("Orders (Count — Log Scale to Show Small Discrepancy Buckets)")
    ax.set_title("14. Order-Level Reconciliation: Recorded Payment vs. (Price + Freight)")
    for i, (cnt, pct) in enumerate(zip(bs["order_count"], bs["pct_of_orders"])):
        ax.text(cnt * 1.12, i, f"{cnt:,} ({pct:.3f}%)", va="center", fontsize=8.3)
    ax.set_xlim(0.7, bs["order_count"].max() * 12)
    fig.text(0.01, -0.03, "Filter: All 99,441 orders; items and payments aggregated separately to order_id before comparison (BRL).", fontsize=8, color=MUTED_COLOR)
    _save("14_payment_reconciliation_discrepancies.png")

    return saved


def run_all() -> dict:
    SUMMARY_DIR.mkdir(parents=True, exist_ok=True)
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)

    tables = load_raw_tables()
    ds_prof, col_prof = profile_datasets(tables)
    ord_sum, status_df, missing_by_status = analyze_orders(tables["orders"])
    temp_sum, monthly, quarterly, yearly = analyze_temporal(tables)
    cust_sum, cohort_counts, cohort_pct = analyze_customers(tables)
    prod_sum, cat_sales, coocc_df = analyze_products(tables)
    pay_sum, ptype, status_recon = analyze_payments_and_reconciliation(tables)
    rev_sum, score_dist, rev_by_status = analyze_reviews(tables)
    geo_sum = analyze_geolocation(tables)
    sel_sum, state_summary, seller_perf = analyze_sellers_and_regions(tables)
    rel_df, fanout_df, unmatched_audit = validate_relationships(tables)
    issue_df = build_issue_register(tables, ord_sum, temp_sum, cust_sum, prod_sum, pay_sum, rev_sum, geo_sum, sel_sum, unmatched_audit)

    # Save machine-readable summaries (aggregated only — no record-level raw dumps!)
    ds_prof.to_csv(SUMMARY_DIR / "dataset_summary.csv", index=False, encoding="utf-8")
    col_prof.to_csv(SUMMARY_DIR / "column_profile.csv", index=False, encoding="utf-8")
    status_df.to_csv(SUMMARY_DIR / "order_status_distribution.csv", index=False, encoding="utf-8")
    missing_by_status.to_csv(SUMMARY_DIR / "order_missing_timestamps_by_status.csv", index=False, encoding="utf-8")
    monthly.to_csv(SUMMARY_DIR / "monthly_orders_and_gmv.csv", index=False, encoding="utf-8")
    quarterly.to_csv(SUMMARY_DIR / "quarterly_summary.csv", index=False, encoding="utf-8")
    yearly.to_csv(SUMMARY_DIR / "yearly_summary.csv", index=False, encoding="utf-8")
    cohort_counts.to_csv(SUMMARY_DIR / "cohort_retention_counts.csv", encoding="utf-8")
    cohort_pct.to_csv(SUMMARY_DIR / "cohort_retention_pct.csv", encoding="utf-8")
    cat_sales.to_csv(SUMMARY_DIR / "category_sales_pareto.csv", index=False, encoding="utf-8")
    coocc_df.to_csv(SUMMARY_DIR / "category_cooccurrence_top25.csv", index=False, encoding="utf-8")
    ptype.to_csv(SUMMARY_DIR / "payment_type_distribution.csv", index=False, encoding="utf-8")
    status_recon.to_csv(SUMMARY_DIR / "payment_reconciliation_by_status.csv", index=False, encoding="utf-8")
    score_dist.to_csv(SUMMARY_DIR / "review_score_distribution.csv", index=False, encoding="utf-8")
    rev_by_status.to_csv(SUMMARY_DIR / "review_scores_by_status.csv", index=False, encoding="utf-8")
    state_summary.to_csv(SUMMARY_DIR / "regional_state_summary.csv", index=False, encoding="utf-8")
    rel_df.to_csv(SUMMARY_DIR / "relationship_validation.csv", index=False, encoding="utf-8")
    fanout_df.to_csv(SUMMARY_DIR / "naive_join_fanout_demo.csv", index=False, encoding="utf-8")
    issue_df.to_csv(PROJECT_ROOT / "reports" / "phase_2" / "DATA_QUALITY_ISSUES.csv", index=False, encoding="utf-8")

    # Generate all 14 EDA figures
    figures = generate_figures(
        tables, col_prof, status_df, monthly, cat_sales, ptype,
        score_dist, state_summary, pay_sum, rev_sum, cust_sum, ord_sum,
    )

    master_summary = {
        "orders": ord_sum,
        "temporal": temp_sum,
        "customers": cust_sum,
        "products": prod_sum,
        "payments_and_reconciliation": pay_sum,
        "reviews": rev_sum,
        "geolocation": geo_sum,
        "sellers_and_regions": sel_sum,
        "unmatched_orders_audit": unmatched_audit,
        "issue_register_counts_by_severity": issue_df["severity"].value_counts().to_dict(),
        "total_issues_logged": int(len(issue_df)),
        "figures_generated": figures,
    }
    (SUMMARY_DIR / "phase2_master_summary.json").write_text(
        json.dumps(master_summary, indent=2, ensure_ascii=False, default=str),
        encoding="utf-8",
    )
    return master_summary


if __name__ == "__main__":
    result = run_all()
    print(f"Phase 2 profiling completed successfully.")
    print(f"Summaries written to: {SUMMARY_DIR}")
    print(f"Figures generated ({len(result['figures_generated'])}): {FIGURE_DIR}")
    print(f"Issues logged: {result['total_issues_logged']} -> {result['issue_register_counts_by_severity']}")
