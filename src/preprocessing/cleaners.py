"""Dataset-specific deterministic cleaning and standardization functions for CommerceIQ.

Each cleaner preserves the source dataset's intended grain and logs every action
to TransformationLogger. Raw source DataFrames are copied before modification.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .common import (
    TransformationLogger,
    deterministic_mode,
    normalize_city_series,
    parse_timestamp_strict,
    standardize_identifier_series,
    standardize_state_series,
    standardize_zip_series,
)
from .config import (
    BRAZIL_LAT_MAX,
    BRAZIL_LAT_MIN,
    BRAZIL_LNG_MAX,
    BRAZIL_LNG_MIN,
    COMPLETE_MONTH_END,
    COMPLETE_MONTH_START,
    DELIVERY_OUTLIER_DAYS,
    MANUAL_CATEGORY_TRANSLATIONS,
    PAYMENT_TYPE_MAP,
    PRODUCT_COLUMN_RENAMES,
    SHIPPING_LIMIT_FUTURE_YEAR_CUTOFF,
    SHIPPING_LIMIT_OUTLIER_GAP_DAYS,
    STATE_TO_REGION,
    UNKNOWN_CATEGORY_EN,
    UNKNOWN_CATEGORY_PT,
    VALID_BRAZIL_STATES,
    YOY_COMPARABLE_MONTHS,
)


def clean_orders(raw_df: pd.DataFrame, logger: TransformationLogger) -> pd.DataFrame:
    """Task 2: Clean olist_orders_dataset.csv preserving all 99,441 rows and statuses."""
    n_before = len(raw_df)
    df = raw_df.copy()

    df["order_id"] = standardize_identifier_series(df["order_id"])
    df["customer_id"] = standardize_identifier_series(df["customer_id"])
    df["order_status"] = df["order_status"].astype("string").str.strip().str.lower()

    ts_cols = [
        "order_purchase_timestamp",
        "order_approved_at",
        "order_delivered_carrier_date",
        "order_delivered_customer_date",
        "order_estimated_delivery_date",
    ]
    total_parse_fails = 0
    for col in ts_cols:
        parsed, fails = parse_timestamp_strict(df[col])
        df[col] = parsed
        total_parse_fails += fails

    # Status indicators
    df["is_delivered"] = (df["order_status"] == "delivered").astype("boolean")
    df["is_canceled"] = (df["order_status"] == "canceled").astype("boolean")
    df["is_unavailable"] = (df["order_status"] == "unavailable").astype("boolean")

    # Required-timestamp completeness flag (only delivered orders require lifecycle timestamps)
    missing_req = df["is_delivered"] & (
        df["order_approved_at"].isna()
        | df["order_delivered_carrier_date"].isna()
        | df["order_delivered_customer_date"].isna()
    )
    missing_deliv_ts = df["is_delivered"] & df["order_delivered_customer_date"].isna()
    non_deliv_with_deliv_ts = (~df["is_delivered"]) & df["order_delivered_customer_date"].notna()

    df["has_missing_required_timestamp"] = missing_req.astype("boolean")
    df["is_delivered_missing_date"] = missing_deliv_ts.astype("boolean")
    df["is_non_delivered_with_delivery_date"] = non_deliv_with_deliv_ts.astype("boolean")

    # Individual chronological anomaly flags (preserve overlap visibility!)
    c_before_a = (df["order_delivered_carrier_date"] < df["order_approved_at"]).fillna(False)
    c_before_p = (df["order_delivered_carrier_date"] < df["order_purchase_timestamp"]).fillna(False)
    d_before_c = (df["order_delivered_customer_date"] < df["order_delivered_carrier_date"]).fillna(False)
    d_before_p = (df["order_delivered_customer_date"] < df["order_purchase_timestamp"]).fillna(False)
    a_before_p = (df["order_approved_at"] < df["order_purchase_timestamp"]).fillna(False)

    df["has_carrier_before_approved"] = c_before_a.astype("boolean")
    df["has_carrier_before_purchase"] = c_before_p.astype("boolean")
    df["has_delivery_before_carrier"] = d_before_c.astype("boolean")
    df["has_chronological_anomaly"] = (
        c_before_a | c_before_p | d_before_c | d_before_p | a_before_p | non_deliv_with_deliv_ts
    ).astype("boolean")

    # Delivery duration (days) computed ONLY when delivered_customer_date exists
    raw_duration = (
        df["order_delivered_customer_date"] - df["order_purchase_timestamp"]
    ).dt.total_seconds() / 86400.0
    df["delivery_duration_days"] = raw_duration.round(4)

    valid_dur = (
        df["is_delivered"]
        & df["order_delivered_customer_date"].notna()
        & (raw_duration >= 0)
    )
    df["is_delivery_duration_valid"] = valid_dur.astype("boolean")
    df["is_delivery_outlier_gt_60d"] = (valid_dur & (raw_duration > DELIVERY_OUTLIER_DAYS)).astype("boolean")
    df["is_eligible_for_delivery_kpi"] = valid_dur.astype("boolean")

    # Primary Delivery SLA Rule: calendar-date comparison (estimated date is always midnight 00:00:00)
    # Orders without valid delivery eligibility receive pd.NA (never silently marked on-time!)
    late_date = pd.Series(pd.NA, index=df.index, dtype="boolean")
    elig_idx = df.index[valid_dur.fillna(False)]
    late_date.loc[elig_idx] = (
        df.loc[elig_idx, "order_delivered_customer_date"].dt.normalize()
        > df.loc[elig_idx, "order_estimated_delivery_date"].dt.normalize()
    )
    df["is_late_delivery"] = late_date

    # Documented sensitivity column: exact timestamp comparison
    late_exact = pd.Series(pd.NA, index=df.index, dtype="boolean")
    late_exact.loc[elig_idx] = (
        df.loc[elig_idx, "order_delivered_customer_date"]
        > df.loc[elig_idx, "order_estimated_delivery_date"]
    )
    df["is_late_delivery_exact_ts"] = late_exact

    # Temporal reporting-period eligibility flags (based on observed Phase 2 coverage)
    ym = df["order_purchase_timestamp"].dt.to_period("M").astype(str)
    df["purchase_year_month"] = ym.astype("string")
    df["is_complete_reporting_month"] = (
        (ym >= COMPLETE_MONTH_START) & (ym <= COMPLETE_MONTH_END)
    ).astype("boolean")
    df["is_yoy_comparable_month"] = (
        df["is_complete_reporting_month"]
        & df["order_purchase_timestamp"].dt.month.isin(YOY_COMPARABLE_MONTHS)
    ).astype("boolean")

    df = df.sort_values("order_id").reset_index(drop=True)

    logger.log(
        "CLN-04", "orders", "Standardize IDs, statuses, and parse 5 timestamp columns",
        n_before, len(df), int(total_parse_fails),
        f"Timestamp parse failures: {total_parse_fails}; all 99,441 rows and 8 statuses preserved.",
    )
    logger.log(
        "CLN-10/CLN-11", "orders", "Add lifecycle, missing-required-ts, anomaly & outlier flags",
        n_before, len(df), int(df["has_chronological_anomaly"].sum()),
        (
            f"delivered_missing_date={int(missing_deliv_ts.sum())}, "
            f"non_deliv_with_date={int(non_deliv_with_deliv_ts.sum())}, "
            f"carrier_before_approved={int(c_before_a.sum())}, "
            f"carrier_before_purchase={int(c_before_p.sum())}, "
            f"delivery_before_carrier={int(d_before_c.sum())}, "
            f"union_chronological_anomalies={int(df['has_chronological_anomaly'].sum())}, "
            f"delivery_gt_60d={int(df['is_delivery_outlier_gt_60d'].sum())}."
        ),
    )
    logger.log(
        "CLN-12/CLN-13", "orders", "Add calendar-date SLA flag & reporting-period flags",
        n_before, len(df), int(df["is_late_delivery"].sum()),
        (
            f"Eligible delivery KPI orders={int(valid_dur.sum())}; "
            f"late_date_only={int(df['is_late_delivery'].sum())} "
            f"vs late_exact_ts={int(df['is_late_delivery_exact_ts'].sum())}; "
            f"complete_month_orders={int(df['is_complete_reporting_month'].sum())}."
        ),
    )
    return df


def clean_customers(
    raw_df: pd.DataFrame,
    geo_zip_set: set[str],
    logger: TransformationLogger,
) -> pd.DataFrame:
    """Task 3: Clean olist_customers_dataset.csv preserving order-level locations & IDs."""
    n_before = len(raw_df)
    df = raw_df.copy()

    df["customer_id"] = standardize_identifier_series(df["customer_id"])
    df["customer_unique_id"] = standardize_identifier_series(df["customer_unique_id"])

    clean_zip, valid_zip = standardize_zip_series(df["customer_zip_code_prefix"])
    df["customer_zip_code_prefix"] = clean_zip
    df["is_valid_zip_prefix"] = valid_zip

    df["customer_city_raw"] = df["customer_city"].astype("string")
    df["customer_city"] = normalize_city_series(df["customer_city"])
    df["customer_state"] = standardize_state_series(df["customer_state"])
    df["customer_macro_region"] = df["customer_state"].map(STATE_TO_REGION).astype("string")
    df["is_valid_state"] = df["customer_state"].isin(VALID_BRAZIL_STATES).astype("boolean")
    df["has_geo_lookup_match"] = df["customer_zip_code_prefix"].isin(geo_zip_set).astype("boolean")

    # Persistent-customer order count and location-drift flags (preserve order-level location!)
    grp = df.groupby("customer_unique_id", observed=True)
    order_cnt = grp["customer_id"].transform("nunique")
    n_zips = grp["customer_zip_code_prefix"].transform("nunique")
    n_cities = grp["customer_city"].transform("nunique")
    n_states = grp["customer_state"].transform("nunique")

    df["customer_total_orders_all"] = order_cnt.astype("Int64")
    df["customer_has_multiple_zips"] = (n_zips > 1).astype("boolean")
    df["customer_has_multiple_cities"] = (n_cities > 1).astype("boolean")
    df["customer_has_multiple_states"] = (n_states > 1).astype("boolean")

    # Reorder cleanly
    cols = [
        "customer_id", "customer_unique_id",
        "customer_zip_code_prefix", "is_valid_zip_prefix",
        "customer_city", "customer_city_raw",
        "customer_state", "customer_macro_region", "is_valid_state",
        "has_geo_lookup_match",
        "customer_total_orders_all",
        "customer_has_multiple_zips", "customer_has_multiple_cities", "customer_has_multiple_states",
    ]
    df = df[cols].sort_values("customer_id").reset_index(drop=True)

    leading_zero_cnt = int(df["customer_zip_code_prefix"].str.startswith("0").sum())
    missing_geo_cnt = int((~df["has_geo_lookup_match"]).sum())
    multi_zip_custs = int(df.loc[df["customer_has_multiple_zips"], "customer_unique_id"].nunique())

    logger.log(
        "CLN-02/CLN-14", "customers", "Standardize IDs, 5-char zips, cities, states & drift flags",
        n_before, len(df), leading_zero_cnt,
        (
            f"Unique customer_id={df['customer_id'].nunique()}, "
            f"customer_unique_id={df['customer_unique_id'].nunique()}; "
            f"rows with leading-zero zip={leading_zero_cnt}; "
            f"missing_geo_rows={missing_geo_cnt}; "
            f"multi-zip persistent customers={multi_zip_custs} (order-level locations preserved)."
        ),
    )
    return df


def clean_geolocation_and_lookup(
    raw_df: pd.DataFrame,
    customers_df: pd.DataFrame,
    sellers_df: pd.DataFrame,
    logger: TransformationLogger,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Task 4: Exact-dedup geolocation_clean + consolidated 1-row/zip geography_lookup + rejected coords audit."""
    n_before = len(raw_df)
    df = raw_df.copy()

    # Step 1: Standardize zip/city/state first? Notice exact dedup MUST match raw columns first (CLN-05)
    raw_dedup_cols = [
        "geolocation_zip_code_prefix",
        "geolocation_lat",
        "geolocation_lng",
        "geolocation_city",
        "geolocation_state",
    ]
    exact_dupe_count = int(df.duplicated(subset=raw_dedup_cols).sum())
    df = df.drop_duplicates(subset=raw_dedup_cols, keep="first").reset_index(drop=True)
    n_after_exact = len(df)

    # Step 2: Zip-code prefix standardization
    clean_zip, valid_zip = standardize_zip_series(df["geolocation_zip_code_prefix"])
    df["geolocation_zip_code_prefix"] = clean_zip
    df["is_valid_zip_prefix"] = valid_zip

    # Step 3: City & state normalization (keep raw city for audit traceability)
    df["geolocation_city_raw"] = df["geolocation_city"].astype("string")
    df["geolocation_city"] = normalize_city_series(df["geolocation_city"])
    df["geolocation_state"] = standardize_state_series(df["geolocation_state"])
    df["is_valid_state"] = df["geolocation_state"].isin(VALID_BRAZIL_STATES).astype("boolean")

    # Step 4: Coordinate validation (Brazil bounding box)
    lat_ok = df["geolocation_lat"].between(BRAZIL_LAT_MIN, BRAZIL_LAT_MAX, inclusive="both")
    lng_ok = df["geolocation_lng"].between(BRAZIL_LNG_MIN, BRAZIL_LNG_MAX, inclusive="both")
    df["is_valid_brazil_coord"] = (lat_ok & lng_ok).astype("boolean")

    rejected_coords = (
        df.loc[~df["is_valid_brazil_coord"], [
            "geolocation_zip_code_prefix", "geolocation_lat", "geolocation_lng",
            "geolocation_city_raw", "geolocation_city", "geolocation_state",
        ]]
        .sort_values(["geolocation_zip_code_prefix", "geolocation_lat", "geolocation_lng"])
        .reset_index(drop=True)
    )

    geo_clean = df[[
        "geolocation_zip_code_prefix", "is_valid_zip_prefix",
        "geolocation_lat", "geolocation_lng", "is_valid_brazil_coord",
        "geolocation_city", "geolocation_city_raw",
        "geolocation_state", "is_valid_state",
    ]].sort_values(
        ["geolocation_zip_code_prefix", "geolocation_lat", "geolocation_lng", "geolocation_city_raw", "geolocation_state"]
    ).reset_index(drop=True)

    logger.log(
        "CLN-05", "geolocation", "Remove exact duplicate rows (raw 5-column signature)",
        n_before, n_after_exact, exact_dupe_count,
        f"Removed {exact_dupe_count} exact duplicates from {n_before} -> {n_after_exact} rows.",
    )
    logger.log(
        "CLN-06/CLN-07", "geolocation", "Standardize 5-char zips, cities, states & flag OOB coords",
        n_after_exact, len(geo_clean), len(rejected_coords),
        (
            f"Flagged {len(rejected_coords)} out-of-Brazil coordinate rows (post exact-dedup); "
            f"raw_cities={raw_df['geolocation_city'].nunique()} -> norm_cities={geo_clean['geolocation_city'].nunique()}."
        ),
    )

    # Step 5: Consolidate to 1 row per zip_code_prefix using ONLY valid Brazil coordinates for medians
    valid_coords = geo_clean[geo_clean["is_valid_brazil_coord"]].copy()

    obs_stats = geo_clean.groupby("geolocation_zip_code_prefix", as_index=False).agg(
        total_obs_count=("geolocation_lat", "count"),
        n_cities_norm=("geolocation_city", "nunique"),
        n_states=("geolocation_state", "nunique"),
        representative_city=("geolocation_city", deterministic_mode),
        representative_state=("geolocation_state", deterministic_mode),
    )
    coord_stats = valid_coords.groupby("geolocation_zip_code_prefix", as_index=False).agg(
        valid_coord_count=("geolocation_lat", "count"),
        median_lat=("geolocation_lat", "median"),
        median_lng=("geolocation_lng", "median"),
    )

    lookup = obs_stats.merge(coord_stats, on="geolocation_zip_code_prefix", how="left")
    lookup = lookup.rename(columns={"geolocation_zip_code_prefix": "zip_code_prefix"})
    lookup["valid_coord_count"] = lookup["valid_coord_count"].fillna(0).astype("Int64")
    lookup["has_city_conflict"] = (lookup["n_cities_norm"] > 1).astype("boolean")
    lookup["has_state_conflict"] = (lookup["n_states"] > 1).astype("boolean")
    lookup["has_geo_conflict"] = (lookup["has_city_conflict"] | lookup["has_state_conflict"]).astype("boolean")
    lookup["has_coordinates"] = lookup["median_lat"].notna().astype("boolean")
    lookup["source_status"] = "geolocation"

    # Step 6: Missing zip prefixes from deduplicated union of customers & sellers
    geo_zips = set(lookup["zip_code_prefix"].dropna())
    cust_missing = customers_df[~customers_df["customer_zip_code_prefix"].isin(geo_zips)][
        ["customer_zip_code_prefix", "customer_city", "customer_state"]
    ].rename(columns={
        "customer_zip_code_prefix": "zip_code_prefix",
        "customer_city": "city",
        "customer_state": "state",
    })
    sell_missing = sellers_df[~sellers_df["seller_zip_code_prefix"].isin(geo_zips)][
        ["seller_zip_code_prefix", "seller_city", "seller_state"]
    ].rename(columns={
        "seller_zip_code_prefix": "zip_code_prefix",
        "seller_city": "city",
        "seller_state": "state",
    })
    missing_union = pd.concat([cust_missing, sell_missing], ignore_index=True)

    if not missing_union.empty:
        fb = missing_union.groupby("zip_code_prefix", as_index=False).agg(
            n_cities_norm=("city", "nunique"),
            n_states=("state", "nunique"),
            representative_city=("city", deterministic_mode),
            representative_state=("state", deterministic_mode),
        )
        fb["total_obs_count"] = 0
        fb["valid_coord_count"] = pd.Series(0, index=fb.index, dtype="Int64")
        fb["median_lat"] = np.nan
        fb["median_lng"] = np.nan
        fb["has_city_conflict"] = (fb["n_cities_norm"] > 1).astype("boolean")
        fb["has_state_conflict"] = (fb["n_states"] > 1).astype("boolean")
        fb["has_geo_conflict"] = (fb["has_city_conflict"] | fb["has_state_conflict"]).astype("boolean")
        fb["has_coordinates"] = pd.Series(False, index=fb.index, dtype="boolean")
        fb["source_status"] = "fallback_customer_seller"
        n_fallback = len(fb)
        lookup = pd.concat([lookup, fb[lookup.columns]], ignore_index=True)
    else:
        n_fallback = 0

    lookup["macro_region"] = lookup["representative_state"].map(STATE_TO_REGION).astype("string")
    lookup["median_lat"] = lookup["median_lat"].round(6)
    lookup["median_lng"] = lookup["median_lng"].round(6)

    lookup_cols = [
        "zip_code_prefix",
        "representative_city",
        "representative_state",
        "macro_region",
        "median_lat",
        "median_lng",
        "valid_coord_count",
        "total_obs_count",
        "has_city_conflict",
        "has_state_conflict",
        "has_geo_conflict",
        "has_coordinates",
        "source_status",
    ]
    lookup = lookup[lookup_cols].sort_values("zip_code_prefix").reset_index(drop=True)

    logger.log(
        "CLN-08/CLN-09", "geography_lookup", "Consolidate 1 row per zip prefix + deduplicated fallback union",
        len(geo_clean), len(lookup), n_fallback,
        (
            f"Geo zip prefixes={len(obs_stats)}; "
            f"fallback union prefixes={n_fallback} "
            f"(cust_missing_unique={cust_missing['zip_code_prefix'].nunique()}, "
            f"sell_missing_unique={sell_missing['zip_code_prefix'].nunique()}); "
            f"city_conflicts={int(lookup['has_city_conflict'].sum())}, "
            f"state_conflicts={int(lookup['has_state_conflict'].sum())}."
        ),
    )
    return geo_clean, lookup, rejected_coords


def clean_category_translation(raw_df: pd.DataFrame, logger: TransformationLogger) -> pd.DataFrame:
    """Task 6: Clean product_category_name_translation.csv (UTF-8 BOM handled at read)."""
    n_before = len(raw_df)
    df = raw_df.copy()

    # Strip any accidental whitespace from headers & values
    df.columns = [c.strip().lstrip("\ufeff") for c in df.columns]
    df["product_category_name"] = df["product_category_name"].astype("string").str.strip().str.lower()
    df["product_category_name_english"] = df["product_category_name_english"].astype("string").str.strip().str.lower()
    df["translation_source"] = "official"

    # Append documented manual translations (distinct from official records)
    extra_rows = []
    for pt_name, en_name in sorted(MANUAL_CATEGORY_TRANSLATIONS.items()):
        if pt_name not in set(df["product_category_name"]):
            extra_rows.append({
                "product_category_name": pt_name,
                "product_category_name_english": en_name,
                "translation_source": "manual",
            })
    # Explicit unknown category row
    if UNKNOWN_CATEGORY_PT not in set(df["product_category_name"]):
        extra_rows.append({
            "product_category_name": UNKNOWN_CATEGORY_PT,
            "product_category_name_english": UNKNOWN_CATEGORY_EN,
            "translation_source": "system_unknown",
        })

    if extra_rows:
        df = pd.concat([df, pd.DataFrame(extra_rows)], ignore_index=True)

    df = df.sort_values("product_category_name").reset_index(drop=True)
    df["product_category_name"] = df["product_category_name"].astype("string")
    df["product_category_name_english"] = df["product_category_name_english"].astype("string")
    df["translation_source"] = df["translation_source"].astype("string")

    logger.log(
        "CLN-01/CLN-15", "category_translation", "Strip BOM, standardize names, append manual & unknown rows",
        n_before, len(df), len(extra_rows),
        f"Official={n_before}, manual={len(MANUAL_CATEGORY_TRANSLATIONS)}, unknown=1.",
    )
    return df


def clean_products(
    raw_df: pd.DataFrame,
    translation_clean: pd.DataFrame,
    logger: TransformationLogger,
) -> pd.DataFrame:
    """Task 5: Clean olist_products_dataset.csv preserving all 32,951 rows and original measurements."""
    n_before = len(raw_df)
    df = raw_df.copy()

    # Standardize typo column names (CLN-03)
    df = df.rename(columns=PRODUCT_COLUMN_RENAMES)
    df["product_id"] = standardize_identifier_series(df["product_id"])

    # Preserve original raw Portuguese category name
    df["product_category_name_raw"] = df["product_category_name"].astype("string")
    df["product_category_name"] = (
        df["product_category_name"]
        .astype("string")
        .str.strip()
        .str.lower()
        .fillna(UNKNOWN_CATEGORY_PT)
    )

    # Left join clean translation lookup (never drops rows!)
    df = df.merge(
        translation_clean[["product_category_name", "product_category_name_english", "translation_source"]],
        on="product_category_name",
        how="left",
    )
    df["product_category_name_english"] = df["product_category_name_english"].fillna(UNKNOWN_CATEGORY_EN).astype("string")
    df["translation_source"] = df["translation_source"].fillna("unmapped").astype("string")

    # Category quality flags
    df["is_category_missing_raw"] = df["product_category_name_raw"].isna().astype("boolean")
    df["is_category_manually_mapped"] = (df["translation_source"] == "manual").astype("boolean")

    # Measurement quality flags (PRESERVE original values — do NOT overwrite or impute!)
    dim_cols = ["product_weight_g", "product_length_cm", "product_height_cm", "product_width_cm"]
    df["is_invalid_weight"] = (df["product_weight_g"].isna() | (df["product_weight_g"] <= 0)).astype("boolean")
    df["has_missing_dimension"] = df[dim_cols].isna().any(axis=1).astype("boolean")

    # Clean integer casting for length/description/photo counts (nullable Int64)
    for col in ["product_name_length", "product_description_length", "product_photos_qty"]:
        df[col] = df[col].astype("Int64")

    cols = [
        "product_id",
        "product_category_name_raw",
        "product_category_name",
        "product_category_name_english",
        "translation_source",
        "is_category_missing_raw",
        "is_category_manually_mapped",
        "product_name_length",
        "product_description_length",
        "product_photos_qty",
        "product_weight_g",
        "product_length_cm",
        "product_height_cm",
        "product_width_cm",
        "is_invalid_weight",
        "has_missing_dimension",
    ]
    df = df[cols].sort_values("product_id").reset_index(drop=True)

    logger.log(
        "CLN-03/CLN-15/CLN-16", "products", "Rename typo cols, map categories (LEFT JOIN), flag invalid measurements",
        n_before, len(df),
        int(df["is_category_missing_raw"].sum() + df["is_category_manually_mapped"].sum()),
        (
            f"Renamed 2 '*_lenght' cols; null_cat={int(df['is_category_missing_raw'].sum())}; "
            f"manual_mapped={int(df['is_category_manually_mapped'].sum())}; "
            f"invalid_weight={int(df['is_invalid_weight'].sum())} (original values preserved); "
            f"missing_dims={int(df['has_missing_dimension'].sum())}."
        ),
    )
    return df


def clean_sellers(
    raw_df: pd.DataFrame,
    geo_zip_set: set[str],
    logger: TransformationLogger,
) -> pd.DataFrame:
    """Task 10: Clean olist_sellers_dataset.csv preserving all 3,095 sellers."""
    n_before = len(raw_df)
    df = raw_df.copy()

    df["seller_id"] = standardize_identifier_series(df["seller_id"])
    clean_zip, valid_zip = standardize_zip_series(df["seller_zip_code_prefix"])
    df["seller_zip_code_prefix"] = clean_zip
    df["is_valid_zip_prefix"] = valid_zip

    df["seller_city_raw"] = df["seller_city"].astype("string")
    df["seller_city"] = normalize_city_series(df["seller_city"])
    df["seller_state"] = standardize_state_series(df["seller_state"])
    df["seller_macro_region"] = df["seller_state"].map(STATE_TO_REGION).astype("string")
    df["is_valid_state"] = df["seller_state"].isin(VALID_BRAZIL_STATES).astype("boolean")
    df["has_geo_lookup_match"] = df["seller_zip_code_prefix"].isin(geo_zip_set).astype("boolean")

    cols = [
        "seller_id", "seller_zip_code_prefix", "is_valid_zip_prefix",
        "seller_city", "seller_city_raw",
        "seller_state", "seller_macro_region", "is_valid_state",
        "has_geo_lookup_match",
    ]
    df = df[cols].sort_values("seller_id").reset_index(drop=True)

    logger.log(
        "CLN-02/CLN-07", "sellers", "Standardize IDs, 5-char zips, cities, states & geo-match flag",
        n_before, len(df), int((~df["has_geo_lookup_match"]).sum()),
        (
            f"Leading-zero zips={int(df['seller_zip_code_prefix'].str.startswith('0').sum())}; "
            f"missing_geo_match={int((~df['has_geo_lookup_match']).sum())}; "
            f"raw_cities={raw_df['seller_city'].nunique()} -> norm_cities={df['seller_city'].nunique()}."
        ),
    )
    return df


def clean_order_items(
    raw_df: pd.DataFrame,
    orders_clean: pd.DataFrame,
    logger: TransformationLogger,
) -> pd.DataFrame:
    """Task 7: Clean olist_order_items_dataset.csv preserving composite key & all monetary totals."""
    n_before = len(raw_df)
    df = raw_df.copy()

    df["order_id"] = standardize_identifier_series(df["order_id"])
    df["order_item_id"] = df["order_item_id"].astype("Int64")
    df["product_id"] = standardize_identifier_series(df["product_id"])
    df["seller_id"] = standardize_identifier_series(df["seller_id"])

    parsed_limit, fails = parse_timestamp_strict(df["shipping_limit_date"])
    df["shipping_limit_date"] = parsed_limit

    # Exact values preserved (no adjustments)
    df["price"] = pd.to_numeric(df["price"], errors="raise")
    df["freight_value"] = pd.to_numeric(df["freight_value"], errors="raise")

    # Join purchase timestamp ONLY for diagnostic shipping-limit gap calculation
    ord_ts = orders_clean[["order_id", "order_purchase_timestamp"]]
    df = df.merge(ord_ts, on="order_id", how="left")
    gap_days = (df["shipping_limit_date"] - df["order_purchase_timestamp"]).dt.total_seconds() / 86400.0
    df["shipping_limit_gap_days"] = gap_days.round(2)
    df = df.drop(columns=["order_purchase_timestamp"])

    df["is_non_positive_price"] = (df["price"] <= 0).astype("boolean")
    df["is_negative_freight"] = (df["freight_value"] < 0).astype("boolean")
    df["is_shipping_limit_future_outlier"] = (
        df["shipping_limit_date"] >= pd.Timestamp(SHIPPING_LIMIT_FUTURE_YEAR_CUTOFF)
    ).astype("boolean")
    df["is_shipping_limit_gap_gt_60d"] = (gap_days > SHIPPING_LIMIT_OUTLIER_GAP_DAYS).fillna(False).astype("boolean")
    df["is_shipping_limit_outlier"] = (
        df["is_shipping_limit_future_outlier"] | df["is_shipping_limit_gap_gt_60d"]
    ).astype("boolean")

    df = df.sort_values(["order_id", "order_item_id"]).reset_index(drop=True)

    logger.log(
        "CLN-17", "order_items", "Standardize IDs, timestamps & flag shipping-limit / numerical anomalies",
        n_before, len(df), int(df["is_shipping_limit_outlier"].sum()),
        (
            f"parse_failures={fails}; "
            f"future_outliers_gte_2019={int(df['is_shipping_limit_future_outlier'].sum())}; "
            f"gap_gt_60d={int(df['is_shipping_limit_gap_gt_60d'].sum())}; "
            f"non_pos_price={int(df['is_non_positive_price'].sum())}; "
            f"neg_freight={int(df['is_negative_freight'].sum())}. All financial values preserved."
        ),
    )
    return df


def clean_payments(raw_df: pd.DataFrame, logger: TransformationLogger) -> pd.DataFrame:
    """Task 8: Clean olist_order_payments_dataset.csv preserving split rows & all financial values."""
    n_before = len(raw_df)
    df = raw_df.copy()

    df["order_id"] = standardize_identifier_series(df["order_id"])
    df["payment_sequential"] = df["payment_sequential"].astype("Int64")
    df["payment_type"] = (
        df["payment_type"].astype("string").str.strip().str.lower().map(lambda v: PAYMENT_TYPE_MAP.get(v, v)).astype("string")
    )
    df["payment_installments"] = df["payment_installments"].astype("Int64")
    df["payment_value"] = pd.to_numeric(df["payment_value"], errors="raise")

    df["is_zero_payment"] = (df["payment_value"] == 0).astype("boolean")
    df["is_negative_payment"] = (df["payment_value"] < 0).astype("boolean")
    df["is_zero_installments"] = (df["payment_installments"] == 0).astype("boolean")
    df["is_undefined_payment_type"] = (df["payment_type"] == "not_defined").astype("boolean")

    ord_pay_cnt = df.groupby("order_id", observed=True)["payment_sequential"].transform("count")
    df["is_split_payment_order"] = (ord_pay_cnt > 1).astype("boolean")

    df = df.sort_values(["order_id", "payment_sequential"]).reset_index(drop=True)

    logger.log(
        "CLN-18", "payments", "Standardize IDs, payment labels & add edge-case flags",
        n_before, len(df),
        int(df["is_zero_payment"].sum() + df["is_zero_installments"].sum()),
        (
            f"zero_payment={int(df['is_zero_payment'].sum())}; "
            f"neg_payment={int(df['is_negative_payment'].sum())}; "
            f"zero_installments={int(df['is_zero_installments'].sum())}; "
            f"not_defined_type={int(df['is_undefined_payment_type'].sum())}; "
            f"split_orders={int(df.loc[df['is_split_payment_order'], 'order_id'].nunique())}. "
            f"All values preserved untouched."
        ),
    )
    return df


def clean_reviews(
    raw_df: pd.DataFrame,
    orders_clean: pd.DataFrame,
    logger: TransformationLogger,
) -> pd.DataFrame:
    """Task 9: Clean olist_order_reviews_dataset.csv preserving composite key (review_id, order_id)."""
    n_before = len(raw_df)
    df = raw_df.copy()

    df["review_id"] = standardize_identifier_series(df["review_id"])
    df["order_id"] = standardize_identifier_series(df["order_id"])
    df["review_score"] = df["review_score"].astype("Int64")

    parsed_create, fail_c = parse_timestamp_strict(df["review_creation_date"])
    parsed_ans, fail_a = parse_timestamp_strict(df["review_answer_timestamp"])
    df["review_creation_date"] = parsed_create
    df["review_answer_timestamp"] = parsed_ans

    df["is_valid_review_score"] = df["review_score"].between(1, 5, inclusive="both").astype("boolean")
    df["has_comment_title"] = df["review_comment_title"].notna().astype("boolean")
    df["has_comment_message"] = df["review_comment_message"].notna().astype("boolean")

    # Duplication / M:N relationship flags (preserve all valid rows!)
    df["is_shared_review_id"] = df.duplicated(subset=["review_id"], keep=False).astype("boolean")
    df["is_multi_review_order"] = df.duplicated(subset=["order_id"], keep=False).astype("boolean")

    # Timing diagnostic flags via LEFT JOIN to order dates
    ord_dates = orders_clean[["order_id", "order_status", "order_purchase_timestamp", "order_delivered_customer_date"]]
    df = df.merge(ord_dates, on="order_id", how="left")

    df["has_answer_before_creation"] = (df["review_answer_timestamp"] < df["review_creation_date"]).fillna(False).astype("boolean")
    df["is_created_before_purchase"] = (df["review_creation_date"] < df["order_purchase_timestamp"]).fillna(False).astype("boolean")
    df["is_created_before_delivery"] = (
        (df["order_status"] == "delivered")
        & df["order_delivered_customer_date"].notna()
        & (df["review_creation_date"] < df["order_delivered_customer_date"])
    ).fillna(False).astype("boolean")
    df["review_response_hours"] = (
        (df["review_answer_timestamp"] - df["review_creation_date"]).dt.total_seconds() / 3600.0
    ).round(2)

    df = df.drop(columns=["order_status", "order_purchase_timestamp", "order_delivered_customer_date"])
    df = df.sort_values(["review_id", "order_id"]).reset_index(drop=True)

    logger.log(
        "CLN-19", "reviews", "Standardize IDs, timestamps, preserve composite key & add timing/M:N flags",
        n_before, len(df),
        int(df["is_shared_review_id"].sum() + df["is_multi_review_order"].sum()),
        (
            f"ts_parse_fails={fail_c + fail_a}; "
            f"shared_review_id_rows={int(df['is_shared_review_id'].sum())}; "
            f"multi_review_order_rows={int(df['is_multi_review_order'].sum())}; "
            f"created_before_delivery_delivered={int(df['is_created_before_delivery'].sum())}; "
            f"created_before_purchase={int(df['is_created_before_purchase'].sum())}; "
            f"answer_before_creation={int(df['has_answer_before_creation'].sum())}. "
            f"No text NLP or row deletion performed."
        ),
    )
    return df
