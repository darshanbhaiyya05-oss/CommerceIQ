-- ============================================================================
-- CommerceIQ — 02_create_dimensions.sql
-- Purpose : Create the 6 conformed dimension tables in schema `dw`.
-- Model   : Multi-fact constellation schema using stable natural business keys.
-- Notes   : Empty structure only; populated during Phase 5 ETL.
-- ============================================================================

-- 1. dw.dim_date — Continuous calendar dimension (2016-09-01 to 2018-12-31 = 852 rows)
--    Covers every operational timestamp (2016-09-04 .. 2018-11-12).
--    Anomalous 2020 shipping_limit_date values are stored as TIMESTAMP attributes on
--    dw.fact_order_items (no FK to dim_date) so reporting calendars remain clean.
CREATE TABLE IF NOT EXISTS dw.dim_date (
    date_key                    DATE            PRIMARY KEY,
    year_num                    SMALLINT        NOT NULL,
    quarter_num                 SMALLINT        NOT NULL,
    year_quarter                CHAR(7)         NOT NULL,
    month_num                   SMALLINT        NOT NULL,
    month_name                  VARCHAR(12)     NOT NULL,
    month_short                 CHAR(3)         NOT NULL,
    year_month                  CHAR(7)         NOT NULL,
    week_of_year                SMALLINT        NOT NULL,
    day_of_month                SMALLINT        NOT NULL,
    day_of_week_iso             SMALLINT        NOT NULL,  -- 1=Mon .. 7=Sun
    day_name                    VARCHAR(12)     NOT NULL,
    is_weekend                  BOOLEAN         NOT NULL,
    is_complete_reporting_month BOOLEAN         NOT NULL,  -- TRUE strictly 2017-02 .. 2018-08
    is_yoy_comparable_month     BOOLEAN         NOT NULL,  -- TRUE strictly Feb-Aug within complete window
    CONSTRAINT chk_dim_date_quarter CHECK (quarter_num BETWEEN 1 AND 4),
    CONSTRAINT chk_dim_date_month   CHECK (month_num BETWEEN 1 AND 12),
    CONSTRAINT chk_dim_date_dow     CHECK (day_of_week_iso BETWEEN 1 AND 7),
    CONSTRAINT chk_dim_date_dom     CHECK (day_of_month BETWEEN 1 AND 31)
);

-- 2. dw.dim_order_status — Conformed status dimension (expected: 8 rows)
--    Enables single-direction consistent status filtering across all 4 fact tables in Power BI.
CREATE TABLE IF NOT EXISTS dw.dim_order_status (
    order_status                VARCHAR(20)     PRIMARY KEY,
    status_group                VARCHAR(20)     NOT NULL,  -- Completed | In-Progress | Failed
    is_delivered                BOOLEAN         NOT NULL,
    is_canceled                 BOOLEAN         NOT NULL,
    is_unavailable              BOOLEAN         NOT NULL,
    is_gmv_eligible             BOOLEAN         NOT NULL,  -- TRUE only for 'delivered'
    status_sort_order           SMALLINT        NOT NULL,
    CONSTRAINT chk_dim_status_values CHECK (
        order_status IN ('delivered','shipped','canceled','unavailable','invoiced','processing','created','approved')
    ),
    CONSTRAINT chk_dim_status_group CHECK (
        status_group IN ('Completed','In-Progress','Failed')
    )
);

-- 3. dw.dim_geography — Conformed zip-code prefix dimension (expected: 19,177 rows)
--    Grain: 1 row per standardized 5-character Brazilian CEP zip-code prefix.
CREATE TABLE IF NOT EXISTS dw.dim_geography (
    zip_code_prefix             VARCHAR(5)      PRIMARY KEY,
    representative_city         VARCHAR(60)     NOT NULL,
    representative_state        CHAR(2)         NOT NULL,
    macro_region                VARCHAR(20)     NOT NULL,
    median_lat                  DOUBLE PRECISION,
    median_lng                  DOUBLE PRECISION,
    valid_coord_count           INTEGER         NOT NULL DEFAULT 0,
    total_obs_count             INTEGER         NOT NULL DEFAULT 0,
    has_city_conflict           BOOLEAN         NOT NULL DEFAULT FALSE,
    has_state_conflict          BOOLEAN         NOT NULL DEFAULT FALSE,
    has_geo_conflict            BOOLEAN         NOT NULL DEFAULT FALSE,
    has_coordinates             BOOLEAN         NOT NULL DEFAULT FALSE,
    source_status               VARCHAR(30)     NOT NULL,
    CONSTRAINT chk_dim_geo_zip CHECK (zip_code_prefix ~ '^[0-9]{5}$'),
    CONSTRAINT chk_dim_geo_state CHECK (
        representative_state IN (
            'AC','AL','AP','AM','BA','CE','DF','ES','GO','MA','MT','MS','MG',
            'PA','PB','PR','PE','PI','RJ','RN','RS','RO','RR','SC','SP','SE','TO'
        )
    ),
    CONSTRAINT chk_dim_geo_region CHECK (
        macro_region IN ('North','Northeast','Central-West','Southeast','South')
    ),
    CONSTRAINT chk_dim_geo_lat CHECK (median_lat IS NULL OR (median_lat BETWEEN -34.0 AND 5.5)),
    CONSTRAINT chk_dim_geo_lng CHECK (median_lng IS NULL OR (median_lng BETWEEN -74.5 AND -32.0)),
    CONSTRAINT chk_dim_geo_counts CHECK (valid_coord_count >= 0 AND total_obs_count >= valid_coord_count),
    CONSTRAINT chk_dim_geo_source CHECK (source_status IN ('geolocation','fallback_customer_seller'))
);

-- 4. dw.dim_customers — Persistent customer entity dimension (expected: 96,096 rows)
--    Grain: 1 row per customer_unique_id.
--    Historical order-time delivery location is preserved on dw.fact_orders (NOT overwritten here).
--    Latest attributes reflect deterministic latest order_purchase_timestamp (tie-break: order_id DESC).
CREATE TABLE IF NOT EXISTS dw.dim_customers (
    customer_unique_id          VARCHAR(32)     PRIMARY KEY,
    first_purchase_date_key     DATE            REFERENCES dw.dim_date (date_key),
    latest_purchase_date_key    DATE            REFERENCES dw.dim_date (date_key),
    latest_zip_code_prefix      VARCHAR(5)      NOT NULL REFERENCES dw.dim_geography (zip_code_prefix),
    latest_city                 VARCHAR(60)     NOT NULL,
    latest_state                CHAR(2)         NOT NULL,
    latest_macro_region         VARCHAR(20)     NOT NULL,
    total_orders_all            INTEGER         NOT NULL,
    has_multiple_zips           BOOLEAN         NOT NULL DEFAULT FALSE,
    has_multiple_cities         BOOLEAN         NOT NULL DEFAULT FALSE,
    has_multiple_states         BOOLEAN         NOT NULL DEFAULT FALSE,
    CONSTRAINT chk_dim_cust_orders CHECK (total_orders_all >= 1),
    CONSTRAINT chk_dim_cust_state CHECK (
        latest_state IN (
            'AC','AL','AP','AM','BA','CE','DF','ES','GO','MA','MT','MS','MG',
            'PA','PB','PR','PE','PI','RJ','RN','RS','RO','RR','SC','SP','SE','TO'
        )
    ),
    CONSTRAINT chk_dim_cust_region CHECK (
        latest_macro_region IN ('North','Northeast','Central-West','Southeast','South')
    )
);

-- 5. dw.dim_products — Product catalog dimension (expected: 32,951 rows)
--    Grain: 1 row per product_id. Merges category translation & provenance.
CREATE TABLE IF NOT EXISTS dw.dim_products (
    product_id                  VARCHAR(32)     PRIMARY KEY,
    product_category_name_raw   VARCHAR(60),
    product_category_name       VARCHAR(60)     NOT NULL,
    category_english            VARCHAR(60)     NOT NULL,
    translation_source          VARCHAR(20)     NOT NULL,
    is_category_missing_raw     BOOLEAN         NOT NULL DEFAULT FALSE,
    is_category_manually_mapped BOOLEAN         NOT NULL DEFAULT FALSE,
    product_name_length         INTEGER,
    product_description_length  INTEGER,
    product_photos_qty          INTEGER,
    product_weight_g            NUMERIC(10, 2),
    product_length_cm           NUMERIC(8, 2),
    product_height_cm           NUMERIC(8, 2),
    product_width_cm            NUMERIC(8, 2),
    is_invalid_weight           BOOLEAN         NOT NULL DEFAULT FALSE,
    has_missing_dimension       BOOLEAN         NOT NULL DEFAULT FALSE,
    CONSTRAINT chk_dim_prod_source CHECK (translation_source IN ('official','manual','system_unknown')),
    CONSTRAINT chk_dim_prod_weight CHECK (product_weight_g IS NULL OR product_weight_g >= 0),
    CONSTRAINT chk_dim_prod_dims CHECK (
        (product_length_cm IS NULL OR product_length_cm > 0)
        AND (product_height_cm IS NULL OR product_height_cm > 0)
        AND (product_width_cm  IS NULL OR product_width_cm  > 0)
    )
);

-- 6. dw.dim_sellers — Merchant dimension (expected: 3,095 rows)
--    Grain: 1 row per seller_id.
CREATE TABLE IF NOT EXISTS dw.dim_sellers (
    seller_id                   VARCHAR(32)     PRIMARY KEY,
    seller_zip_code_prefix      VARCHAR(5)      NOT NULL REFERENCES dw.dim_geography (zip_code_prefix),
    seller_city                 VARCHAR(60)     NOT NULL,
    seller_state                CHAR(2)         NOT NULL,
    seller_macro_region         VARCHAR(20)     NOT NULL,
    has_geo_lookup_match        BOOLEAN         NOT NULL DEFAULT FALSE,
    CONSTRAINT chk_dim_sell_state CHECK (
        seller_state IN (
            'AC','AL','AP','AM','BA','CE','DF','ES','GO','MA','MT','MS','MG',
            'PA','PB','PR','PE','PI','RJ','RN','RS','RO','RR','SC','SP','SE','TO'
        )
    ),
    CONSTRAINT chk_dim_sell_region CHECK (
        seller_macro_region IN ('North','Northeast','Central-West','Southeast','South')
    )
);

COMMENT ON TABLE dw.dim_date IS 'Continuous calendar dimension (2016-09-01 to 2018-12-31) with Phase 2 completeness flags.';
COMMENT ON TABLE dw.dim_order_status IS 'Conformed order-status dimension for consistent cross-fact filtering.';
COMMENT ON TABLE dw.dim_geography IS 'Conformed 5-char CEP zip-prefix lookup (19,015 geo + 162 fallback prefixes).';
COMMENT ON TABLE dw.dim_customers IS 'Persistent customer dimension (latest observed attributes only; order-time location kept on fact_orders).';
COMMENT ON TABLE dw.dim_products IS 'Product catalog dimension with English category display label & translation provenance.';
COMMENT ON TABLE dw.dim_sellers IS 'Seller dimension preserving original seller city/state attributes alongside zip FK.';
