-- ============================================================================
-- CommerceIQ — 01_create_staging_tables.sql
-- Purpose : Create the 10 staging tables mirroring data/processed/staging/*.csv.
-- Notes   : No data loaded here. Preserves source IDs, quality flags, raw values,
--           and exact decimal precision (NUMERIC) for monetary columns.
-- ============================================================================

-- 1. staging.orders <- orders_clean.csv (expected: 99,441 rows)
CREATE TABLE IF NOT EXISTS staging.orders (
    order_id                            VARCHAR(32)     PRIMARY KEY,
    customer_id                         VARCHAR(32)     NOT NULL,
    order_status                        VARCHAR(20)     NOT NULL,
    order_purchase_timestamp            TIMESTAMP       NOT NULL,
    order_approved_at                   TIMESTAMP,
    order_delivered_carrier_date        TIMESTAMP,
    order_delivered_customer_date       TIMESTAMP,
    order_estimated_delivery_date       TIMESTAMP       NOT NULL,
    is_delivered                        BOOLEAN         NOT NULL,
    is_canceled                         BOOLEAN         NOT NULL,
    is_unavailable                      BOOLEAN         NOT NULL,
    has_missing_required_timestamp      BOOLEAN         NOT NULL,
    is_delivered_missing_date           BOOLEAN         NOT NULL,
    is_non_delivered_with_delivery_date BOOLEAN         NOT NULL,
    has_carrier_before_approved         BOOLEAN         NOT NULL,
    has_carrier_before_purchase         BOOLEAN         NOT NULL,
    has_delivery_before_carrier         BOOLEAN         NOT NULL,
    has_chronological_anomaly           BOOLEAN         NOT NULL,
    delivery_duration_days              NUMERIC(10, 4),
    is_delivery_duration_valid          BOOLEAN         NOT NULL,
    is_delivery_outlier_gt_60d          BOOLEAN         NOT NULL,
    is_eligible_for_delivery_kpi        BOOLEAN         NOT NULL,
    is_late_delivery                    BOOLEAN,
    is_late_delivery_exact_ts           BOOLEAN,
    purchase_year_month                 CHAR(7)         NOT NULL,
    is_complete_reporting_month         BOOLEAN         NOT NULL,
    is_yoy_comparable_month             BOOLEAN         NOT NULL
);

-- 2. staging.customers <- customers_clean.csv (expected: 99,441 rows)
CREATE TABLE IF NOT EXISTS staging.customers (
    customer_id                         VARCHAR(32)     PRIMARY KEY,
    customer_unique_id                  VARCHAR(32)     NOT NULL,
    customer_zip_code_prefix            VARCHAR(5)      NOT NULL,
    is_valid_zip_prefix                 BOOLEAN         NOT NULL,
    customer_city                       VARCHAR(60)     NOT NULL,
    customer_city_raw                   VARCHAR(60)     NOT NULL,
    customer_state                      CHAR(2)         NOT NULL,
    customer_macro_region               VARCHAR(20)     NOT NULL,
    is_valid_state                      BOOLEAN         NOT NULL,
    has_geo_lookup_match                BOOLEAN         NOT NULL,
    customer_total_orders_all           INTEGER         NOT NULL,
    customer_has_multiple_zips          BOOLEAN         NOT NULL,
    customer_has_multiple_cities        BOOLEAN         NOT NULL,
    customer_has_multiple_states        BOOLEAN         NOT NULL
);

-- 3. staging.order_items <- order_items_clean.csv (expected: 112,650 rows)
CREATE TABLE IF NOT EXISTS staging.order_items (
    order_id                            VARCHAR(32)     NOT NULL,
    order_item_id                       INTEGER         NOT NULL,
    product_id                          VARCHAR(32)     NOT NULL,
    seller_id                           VARCHAR(32)     NOT NULL,
    shipping_limit_date                 TIMESTAMP       NOT NULL,
    price                               NUMERIC(12, 2)  NOT NULL,
    freight_value                       NUMERIC(12, 2)  NOT NULL,
    shipping_limit_gap_days             NUMERIC(10, 2)  NOT NULL,
    is_non_positive_price               BOOLEAN         NOT NULL,
    is_negative_freight                 BOOLEAN         NOT NULL,
    is_shipping_limit_future_outlier    BOOLEAN         NOT NULL,
    is_shipping_limit_gap_gt_60d        BOOLEAN         NOT NULL,
    is_shipping_limit_outlier           BOOLEAN         NOT NULL,
    PRIMARY KEY (order_id, order_item_id)
);

-- 4. staging.payments <- payments_clean.csv (expected: 103,886 rows)
CREATE TABLE IF NOT EXISTS staging.payments (
    order_id                            VARCHAR(32)     NOT NULL,
    payment_sequential                  INTEGER         NOT NULL,
    payment_type                        VARCHAR(20)     NOT NULL,
    payment_installments                SMALLINT        NOT NULL,
    payment_value                       NUMERIC(12, 2)  NOT NULL,
    is_zero_payment                     BOOLEAN         NOT NULL,
    is_negative_payment                 BOOLEAN         NOT NULL,
    is_zero_installments                BOOLEAN         NOT NULL,
    is_undefined_payment_type           BOOLEAN         NOT NULL,
    is_split_payment_order              BOOLEAN         NOT NULL,
    PRIMARY KEY (order_id, payment_sequential)
);

-- 5. staging.reviews <- reviews_clean.csv (expected: 99,224 rows)
-- NOTE: review_comment_title / message retained here ONLY (text NLP out of core DW/BI scope).
CREATE TABLE IF NOT EXISTS staging.reviews (
    review_id                           VARCHAR(32)     NOT NULL,
    order_id                            VARCHAR(32)     NOT NULL,
    review_score                        SMALLINT        NOT NULL,
    review_comment_title                TEXT,
    review_comment_message              TEXT,
    review_creation_date                TIMESTAMP       NOT NULL,
    review_answer_timestamp             TIMESTAMP       NOT NULL,
    is_valid_review_score               BOOLEAN         NOT NULL,
    has_comment_title                   BOOLEAN         NOT NULL,
    has_comment_message                 BOOLEAN         NOT NULL,
    is_shared_review_id                 BOOLEAN         NOT NULL,
    is_multi_review_order               BOOLEAN         NOT NULL,
    has_answer_before_creation          BOOLEAN         NOT NULL,
    is_created_before_purchase          BOOLEAN         NOT NULL,
    is_created_before_delivery          BOOLEAN         NOT NULL,
    review_response_hours               NUMERIC(10, 2)  NOT NULL,
    PRIMARY KEY (review_id, order_id)
);

-- 6. staging.products <- products_clean.csv (expected: 32,951 rows)
CREATE TABLE IF NOT EXISTS staging.products (
    product_id                          VARCHAR(32)     PRIMARY KEY,
    product_category_name_raw           VARCHAR(60),
    product_category_name               VARCHAR(60)     NOT NULL,
    product_category_name_english       VARCHAR(60)     NOT NULL,
    translation_source                  VARCHAR(20)     NOT NULL,
    is_category_missing_raw             BOOLEAN         NOT NULL,
    is_category_manually_mapped         BOOLEAN         NOT NULL,
    product_name_length                 INTEGER,
    product_description_length          INTEGER,
    product_photos_qty                  INTEGER,
    product_weight_g                    NUMERIC(10, 2),
    product_length_cm                   NUMERIC(8, 2),
    product_height_cm                   NUMERIC(8, 2),
    product_width_cm                    NUMERIC(8, 2),
    is_invalid_weight                   BOOLEAN         NOT NULL,
    has_missing_dimension               BOOLEAN         NOT NULL
);

-- 7. staging.sellers <- sellers_clean.csv (expected: 3,095 rows)
CREATE TABLE IF NOT EXISTS staging.sellers (
    seller_id                           VARCHAR(32)     PRIMARY KEY,
    seller_zip_code_prefix              VARCHAR(5)      NOT NULL,
    is_valid_zip_prefix                 BOOLEAN         NOT NULL,
    seller_city                         VARCHAR(60)     NOT NULL,
    seller_city_raw                     VARCHAR(60)     NOT NULL,
    seller_state                        CHAR(2)         NOT NULL,
    seller_macro_region                 VARCHAR(20)     NOT NULL,
    is_valid_state                      BOOLEAN         NOT NULL,
    has_geo_lookup_match                BOOLEAN         NOT NULL
);

-- 8. staging.category_translation <- category_translation_clean.csv (expected: 74 rows)
CREATE TABLE IF NOT EXISTS staging.category_translation (
    product_category_name               VARCHAR(60)     PRIMARY KEY,
    product_category_name_english       VARCHAR(60)     NOT NULL,
    translation_source                  VARCHAR(20)     NOT NULL
);

-- 9. staging.geolocation <- geolocation_clean.csv (expected: 738,332 rows, exact-deduped observations)
CREATE TABLE IF NOT EXISTS staging.geolocation (
    geolocation_zip_code_prefix         VARCHAR(5)      NOT NULL,
    is_valid_zip_prefix                 BOOLEAN         NOT NULL,
    geolocation_lat                     DOUBLE PRECISION NOT NULL,
    geolocation_lng                     DOUBLE PRECISION NOT NULL,
    is_valid_brazil_coord               BOOLEAN         NOT NULL,
    geolocation_city                    VARCHAR(60)     NOT NULL,
    geolocation_city_raw                VARCHAR(60)     NOT NULL,
    geolocation_state                   CHAR(2)         NOT NULL,
    is_valid_state                      BOOLEAN         NOT NULL
);

-- 10. staging.geography_lookup <- geography_lookup.csv (expected: 19,177 rows)
CREATE TABLE IF NOT EXISTS staging.geography_lookup (
    zip_code_prefix                     VARCHAR(5)      PRIMARY KEY,
    representative_city                 VARCHAR(60)     NOT NULL,
    representative_state                CHAR(2)         NOT NULL,
    macro_region                        VARCHAR(20)     NOT NULL,
    median_lat                          DOUBLE PRECISION,
    median_lng                          DOUBLE PRECISION,
    valid_coord_count                   INTEGER         NOT NULL,
    total_obs_count                     INTEGER         NOT NULL,
    has_city_conflict                   BOOLEAN         NOT NULL,
    has_state_conflict                  BOOLEAN         NOT NULL,
    has_geo_conflict                    BOOLEAN         NOT NULL,
    has_coordinates                     BOOLEAN         NOT NULL,
    source_status                       VARCHAR(30)     NOT NULL
);

COMMENT ON TABLE staging.geolocation IS 'Exact-deduplicated coordinate observations (audit/lineage table; NOT joined directly to facts).';
COMMENT ON TABLE staging.geography_lookup IS 'Consolidated 1-row-per-zip lookup feeding dw.dim_geography (19,015 geo + 162 fallback prefixes).';
