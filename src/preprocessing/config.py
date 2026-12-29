"""Central configuration and documented reference constants for CommerceIQ preprocessing.

All paths are computed relative to the repository root (zero hardcoded machine paths).
"""

from __future__ import annotations

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
STAGING_DIR = PROJECT_ROOT / "data" / "processed" / "staging"
DOCS_DIR = PROJECT_ROOT / "docs"
REPORTS_DIR = PROJECT_ROOT / "reports" / "phase_3"

RAW_MANIFEST_PATH = DOCS_DIR / "DATASET_MANIFEST.csv"
PROCESSED_MANIFEST_PATH = DOCS_DIR / "PROCESSED_DATA_MANIFEST.csv"
TRANSFORMATION_LOG_PATH = REPORTS_DIR / "TRANSFORMATION_LOG.csv"
BEFORE_AFTER_PATH = REPORTS_DIR / "DATA_QUALITY_BEFORE_AFTER.csv"
VALIDATION_JSON_PATH = REPORTS_DIR / "VALIDATION_RESULTS.json"
REJECTED_GEO_COORDS_PATH = REPORTS_DIR / "rejected_geolocation_coordinates.csv"

EXPECTED_RAW_FILES = {
    "orders": "olist_orders_dataset.csv",
    "customers": "olist_customers_dataset.csv",
    "order_items": "olist_order_items_dataset.csv",
    "payments": "olist_order_payments_dataset.csv",
    "reviews": "olist_order_reviews_dataset.csv",
    "products": "olist_products_dataset.csv",
    "sellers": "olist_sellers_dataset.csv",
    "geolocation": "olist_geolocation_dataset.csv",
    "translation": "product_category_name_translation.csv",
}

STAGING_FILES = {
    "orders": "orders_clean.csv",
    "customers": "customers_clean.csv",
    "order_items": "order_items_clean.csv",
    "payments": "payments_clean.csv",
    "reviews": "reviews_clean.csv",
    "products": "products_clean.csv",
    "sellers": "sellers_clean.csv",
    "translation": "category_translation_clean.csv",
    "geolocation": "geolocation_clean.csv",
    "geography_lookup": "geography_lookup.csv",
}

# Approximate Brazil geographic bounding box (mainland + coastal islands, incl. Fernando de Noronha)
BRAZIL_LAT_MIN = -34.0
BRAZIL_LAT_MAX = 5.5
BRAZIL_LNG_MIN = -74.5
BRAZIL_LNG_MAX = -32.0

# Official IBGE Brazilian Macro-Region mapping (26 states + Federal District)
STATE_TO_REGION = {
    "AC": "North", "AP": "North", "AM": "North", "PA": "North",
    "RO": "North", "RR": "North", "TO": "North",
    "AL": "Northeast", "BA": "Northeast", "CE": "Northeast", "MA": "Northeast",
    "PB": "Northeast", "PE": "Northeast", "PI": "Northeast", "RN": "Northeast", "SE": "Northeast",
    "DF": "Central-West", "GO": "Central-West", "MT": "Central-West", "MS": "Central-West",
    "ES": "Southeast", "MG": "Southeast", "RJ": "Southeast", "SP": "Southeast",
    "PR": "South", "RS": "South", "SC": "South",
}

VALID_BRAZIL_STATES = frozenset(STATE_TO_REGION.keys())

# Provisional observed complete-reporting period rules (from Phase 2 active-day coverage audit)
COMPLETE_MONTH_START = "2017-02"
COMPLETE_MONTH_END = "2018-08"
YOY_COMPARABLE_MONTHS = frozenset({2, 3, 4, 5, 6, 7, 8})  # February through August

# Diagnostic threshold for shipping_limit_date gap (days after purchase)
SHIPPING_LIMIT_OUTLIER_GAP_DAYS = 60.0
SHIPPING_LIMIT_FUTURE_YEAR_CUTOFF = "2019-01-01"
DELIVERY_OUTLIER_DAYS = 60.0

# Documented manual English display labels for Portuguese categories absent from official translation CSV
MANUAL_CATEGORY_TRANSLATIONS = {
    "pc_gamer": "pc_gamer",
    "portateis_cozinha_e_preparadores_de_alimentos": "small_appliances_kitchen_food_prep",
}
UNKNOWN_CATEGORY_PT = "unknown"
UNKNOWN_CATEGORY_EN = "Unknown"

# Product raw column typo corrections
PRODUCT_COLUMN_RENAMES = {
    "product_name_lenght": "product_name_length",
    "product_description_lenght": "product_description_length",
}

# Payment method label normalization mapping
PAYMENT_TYPE_MAP = {
    "credit_card": "credit_card",
    "boleto": "boleto",
    "voucher": "voucher",
    "debit_card": "debit_card",
    "not_defined": "not_defined",
}
