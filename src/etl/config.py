"""Central ETL configuration, table mappings, expected counts, and benchmarks.

All paths are computed relative to repository root (zero hardcoded machine paths).
"""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
STAGING_DIR = PROJECT_ROOT / "data" / "processed" / "staging"
DOCS_DIR = PROJECT_ROOT / "docs"
REPORTS_DIR = PROJECT_ROOT / "reports" / "phase_5"

RAW_MANIFEST_PATH = DOCS_DIR / "DATASET_MANIFEST.csv"
PROCESSED_MANIFEST_PATH = DOCS_DIR / "PROCESSED_DATA_MANIFEST.csv"

ETL_LOG_PATH = REPORTS_DIR / "ETL_EXECUTION_LOG.csv"
TABLE_COUNTS_PATH = REPORTS_DIR / "TABLE_ROW_COUNTS.csv"
FINANCIAL_RECON_PATH = REPORTS_DIR / "FINANCIAL_RECONCILIATION.csv"
VALIDATION_JSON_PATH = REPORTS_DIR / "VALIDATION_RESULTS.json"

REQUIRED_SCHEMAS = ("staging", "dw", "analytics")

# Exact staging CSV -> PostgreSQL staging table load order & expected counts
STAGING_LOAD_SPEC: list[dict] = [
    {"key": "orders", "file": "orders_clean.csv", "table": "staging.orders", "expected_rows": 99441, "pk": ["order_id"]},
    {"key": "customers", "file": "customers_clean.csv", "table": "staging.customers", "expected_rows": 99441, "pk": ["customer_id"]},
    {"key": "order_items", "file": "order_items_clean.csv", "table": "staging.order_items", "expected_rows": 112650, "pk": ["order_id", "order_item_id"]},
    {"key": "payments", "file": "payments_clean.csv", "table": "staging.payments", "expected_rows": 103886, "pk": ["order_id", "payment_sequential"]},
    {"key": "reviews", "file": "reviews_clean.csv", "table": "staging.reviews", "expected_rows": 99224, "pk": ["review_id", "order_id"]},
    {"key": "products", "file": "products_clean.csv", "table": "staging.products", "expected_rows": 32951, "pk": ["product_id"]},
    {"key": "sellers", "file": "sellers_clean.csv", "table": "staging.sellers", "expected_rows": 3095, "pk": ["seller_id"]},
    {"key": "translation", "file": "category_translation_clean.csv", "table": "staging.category_translation", "expected_rows": 74, "pk": ["product_category_name"]},
    {"key": "geolocation", "file": "geolocation_clean.csv", "table": "staging.geolocation", "expected_rows": 738332, "pk": None},
    {"key": "geography_lookup", "file": "geography_lookup.csv", "table": "staging.geography_lookup", "expected_rows": 19177, "pk": ["zip_code_prefix"]},
]

# Warehouse load order respecting foreign-key dependencies
DW_EXPECTED_COUNTS: dict[str, int] = {
    "dw.dim_date": 852,
    "dw.dim_order_status": 8,
    "dw.dim_geography": 19177,
    "dw.dim_customers": 96096,
    "dw.dim_products": 32951,
    "dw.dim_sellers": 3095,
    "dw.fact_orders": 99441,
    "dw.fact_order_items": 112650,
    "dw.fact_payments": 103886,
    "dw.fact_reviews": 99224,
}

# Dim date calendar span covering all operational order & review timestamps
DIM_DATE_START = "2016-09-01"
DIM_DATE_END = "2018-12-31"
COMPLETE_MONTH_START = "2017-02"
COMPLETE_MONTH_END = "2018-08"

# Financial validation reference benchmarks (exact Decimal; never hardcoded outputs)
FINANCIAL_BENCHMARKS_BRL: dict[str, Decimal] = {
    "all_orders_merchandise": Decimal("13591643.70"),
    "all_orders_freight": Decimal("2251909.54"),
    "all_orders_payments": Decimal("16008872.12"),
    "delivered_gmv": Decimal("13221498.11"),
    "delivered_freight": Decimal("2198275.64"),
    "delivered_gross": Decimal("15419773.75"),
    "delivered_payments": Decimal("15422461.77"),
}

# Business observation benchmarks (Phase 2 & 3 verified)
BUSINESS_BENCHMARKS: dict[str, int] = {
    "delivered_orders": 96478,
    "unique_persistent_customers": 96096,
    "delivered_unique_customers": 93358,
    "orders_without_items": 775,
    "orders_without_payments": 1,
    "orders_without_reviews": 768,
    "late_deliveries_date_only": 6534,
}
