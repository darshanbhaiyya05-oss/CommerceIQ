-- ============================================================================
-- CommerceIQ — 03_create_fact_tables.sql
-- Purpose : Create the 4 grain-separated fact tables in schema `dw`.
-- Model   : Multi-fact constellation schema (prevents fan-out duplication).
-- Notes   : Empty structure only; populated during Phase 5 ETL.
-- ============================================================================

-- 1. dw.fact_orders — Order lifecycle & delivery SLA fact (expected: 99,441 rows)
--    Grain: 1 row per order_id.
--    Preserves historical order-time delivery geography (zip FK + source city/state/region).
CREATE TABLE IF NOT EXISTS dw.fact_orders (
    order_id                            VARCHAR(32)     PRIMARY KEY,
    customer_id                         VARCHAR(32)     NOT NULL UNIQUE,   -- transactional order-level key
    customer_unique_id                  VARCHAR(32)     NOT NULL REFERENCES dw.dim_customers (customer_unique_id),
    order_status                        VARCHAR(20)     NOT NULL REFERENCES dw.dim_order_status (order_status),
    order_zip_code_prefix               VARCHAR(5)      NOT NULL REFERENCES dw.dim_geography (zip_code_prefix),
    order_city                          VARCHAR(60)     NOT NULL,          -- historical order-time city (normalized)
    order_state                         CHAR(2)         NOT NULL,          -- historical order-time state
    order_macro_region                  VARCHAR(20)     NOT NULL,          -- historical order-time IBGE region
    purchase_date_key                   DATE            NOT NULL REFERENCES dw.dim_date (date_key),
    approved_date_key                   DATE            REFERENCES dw.dim_date (date_key),
    carrier_date_key                    DATE            REFERENCES dw.dim_date (date_key),
    delivered_date_key                  DATE            REFERENCES dw.dim_date (date_key),
    estimated_date_key                  DATE            NOT NULL REFERENCES dw.dim_date (date_key),
    order_purchase_timestamp            TIMESTAMP       NOT NULL,
    order_approved_at                   TIMESTAMP,
    order_delivered_carrier_date        TIMESTAMP,
    order_delivered_customer_date       TIMESTAMP,
    order_estimated_delivery_date       TIMESTAMP       NOT NULL,
    delivery_duration_days              NUMERIC(10, 4),
    is_delivered_missing_date           BOOLEAN         NOT NULL DEFAULT FALSE,
    is_non_delivered_with_delivery_date BOOLEAN         NOT NULL DEFAULT FALSE,
    has_missing_required_timestamp      BOOLEAN         NOT NULL DEFAULT FALSE,
    has_carrier_before_approved         BOOLEAN         NOT NULL DEFAULT FALSE,
    has_carrier_before_purchase         BOOLEAN         NOT NULL DEFAULT FALSE,
    has_delivery_before_carrier         BOOLEAN         NOT NULL DEFAULT FALSE,
    has_chronological_anomaly           BOOLEAN         NOT NULL DEFAULT FALSE,
    is_delivery_duration_valid          BOOLEAN         NOT NULL DEFAULT FALSE,
    is_delivery_outlier_gt_60d          BOOLEAN         NOT NULL DEFAULT FALSE,
    is_eligible_for_delivery_kpi        BOOLEAN         NOT NULL DEFAULT FALSE,
    is_late_delivery                    BOOLEAN,                           -- NULL when ineligible (calendar-date SLA)
    is_late_delivery_exact_ts           BOOLEAN,                           -- NULL when ineligible (sensitivity SLA)
    is_complete_reporting_month         BOOLEAN         NOT NULL,
    is_yoy_comparable_month             BOOLEAN         NOT NULL,
    CONSTRAINT chk_fact_orders_state CHECK (
        order_state IN (
            'AC','AL','AP','AM','BA','CE','DF','ES','GO','MA','MT','MS','MG',
            'PA','PB','PR','PE','PI','RJ','RN','RS','RO','RR','SC','SP','SE','TO'
        )
    ),
    CONSTRAINT chk_fact_orders_region CHECK (
        order_macro_region IN ('North','Northeast','Central-West','Southeast','South')
    ),
    CONSTRAINT chk_fact_orders_sla_null CHECK (
        is_eligible_for_delivery_kpi OR (is_late_delivery IS NULL AND is_late_delivery_exact_ts IS NULL)
    )
);

-- 2. dw.fact_order_items — Merchandise & freight line-item fact (expected: 112,650 rows)
--    Grain: 1 row per (order_id, order_item_id).
--    Inherits conformed customer, order_status, order_zip, and purchase_date_key from order
--    during Phase 5 ETL for direct single-direction star filtering in Power BI.
CREATE TABLE IF NOT EXISTS dw.fact_order_items (
    order_id                            VARCHAR(32)     NOT NULL REFERENCES dw.fact_orders (order_id),
    order_item_id                       INTEGER         NOT NULL,
    product_id                          VARCHAR(32)     NOT NULL REFERENCES dw.dim_products (product_id),
    seller_id                           VARCHAR(32)     NOT NULL REFERENCES dw.dim_sellers (seller_id),
    customer_unique_id                  VARCHAR(32)     NOT NULL REFERENCES dw.dim_customers (customer_unique_id),
    order_status                        VARCHAR(20)     NOT NULL REFERENCES dw.dim_order_status (order_status),
    order_zip_code_prefix               VARCHAR(5)      NOT NULL REFERENCES dw.dim_geography (zip_code_prefix),
    purchase_date_key                   DATE            NOT NULL REFERENCES dw.dim_date (date_key),
    shipping_limit_date                 TIMESTAMP       NOT NULL,          -- no FK to dim_date (4 anomalous 2020 rows)
    price                               NUMERIC(12, 2)  NOT NULL,          -- BRL merchandise price (excl. freight)
    freight_value                       NUMERIC(12, 2)  NOT NULL,          -- BRL shipping fee charged to buyer
    shipping_limit_gap_days             NUMERIC(10, 2)  NOT NULL,
    is_shipping_limit_future_outlier    BOOLEAN         NOT NULL DEFAULT FALSE,
    is_shipping_limit_gap_gt_60d        BOOLEAN         NOT NULL DEFAULT FALSE,
    is_shipping_limit_outlier           BOOLEAN         NOT NULL DEFAULT FALSE,
    PRIMARY KEY (order_id, order_item_id),
    CONSTRAINT chk_fact_items_item_id CHECK (order_item_id >= 1),
    CONSTRAINT chk_fact_items_price   CHECK (price > 0),                   -- verified min=0.85, 0 non-positive
    CONSTRAINT chk_fact_items_freight CHECK (freight_value >= 0)           -- verified min=0.00, 0 negative
);

-- 3. dw.fact_payments — Order payment transaction fact (expected: 103,886 rows)
--    Grain: 1 row per (order_id, payment_sequential).
--    Intentionally NO FK to dim_products or dim_sellers (prevents invalid allocation/fan-out).
CREATE TABLE IF NOT EXISTS dw.fact_payments (
    order_id                            VARCHAR(32)     NOT NULL REFERENCES dw.fact_orders (order_id),
    payment_sequential                  INTEGER         NOT NULL,
    customer_unique_id                  VARCHAR(32)     NOT NULL REFERENCES dw.dim_customers (customer_unique_id),
    order_status                        VARCHAR(20)     NOT NULL REFERENCES dw.dim_order_status (order_status),
    order_zip_code_prefix               VARCHAR(5)      NOT NULL REFERENCES dw.dim_geography (zip_code_prefix),
    purchase_date_key                   DATE            NOT NULL REFERENCES dw.dim_date (date_key),
    payment_type                        VARCHAR(20)     NOT NULL,
    payment_installments                SMALLINT        NOT NULL,
    payment_value                       NUMERIC(12, 2)  NOT NULL,          -- BRL recorded payment (NOT net cash settlement)
    is_zero_payment                     BOOLEAN         NOT NULL DEFAULT FALSE,
    is_zero_installments                BOOLEAN         NOT NULL DEFAULT FALSE,
    is_undefined_payment_type           BOOLEAN         NOT NULL DEFAULT FALSE,
    is_split_payment_order              BOOLEAN         NOT NULL DEFAULT FALSE,
    PRIMARY KEY (order_id, payment_sequential),
    CONSTRAINT chk_fact_pay_seq   CHECK (payment_sequential >= 1),
    CONSTRAINT chk_fact_pay_type  CHECK (payment_type IN ('credit_card','boleto','voucher','debit_card','not_defined')),
    CONSTRAINT chk_fact_pay_inst  CHECK (payment_installments >= 0),       -- preserves 2 zero-installment rows
    CONSTRAINT chk_fact_pay_val   CHECK (payment_value >= 0)               -- preserves 9 zero-value rows
);

-- 4. dw.fact_reviews — Post-purchase review fact (expected: 99,224 rows)
--    Grain: 1 row per (review_id, order_id).
--    Intentionally NO FK to dim_products/dim_sellers; text comments remain in staging.reviews only.
CREATE TABLE IF NOT EXISTS dw.fact_reviews (
    review_id                           VARCHAR(32)     NOT NULL,
    order_id                            VARCHAR(32)     NOT NULL REFERENCES dw.fact_orders (order_id),
    customer_unique_id                  VARCHAR(32)     NOT NULL REFERENCES dw.dim_customers (customer_unique_id),
    order_status                        VARCHAR(20)     NOT NULL REFERENCES dw.dim_order_status (order_status),
    order_zip_code_prefix               VARCHAR(5)      NOT NULL REFERENCES dw.dim_geography (zip_code_prefix),
    purchase_date_key                   DATE            NOT NULL REFERENCES dw.dim_date (date_key),
    review_creation_date_key            DATE            NOT NULL REFERENCES dw.dim_date (date_key),
    review_answer_date_key              DATE            NOT NULL REFERENCES dw.dim_date (date_key),
    review_score                        SMALLINT        NOT NULL,
    review_creation_date                TIMESTAMP       NOT NULL,
    review_answer_timestamp             TIMESTAMP       NOT NULL,
    review_response_hours               NUMERIC(10, 2)  NOT NULL,
    has_comment_title                   BOOLEAN         NOT NULL DEFAULT FALSE,
    has_comment_message                 BOOLEAN         NOT NULL DEFAULT FALSE,
    is_shared_review_id                 BOOLEAN         NOT NULL DEFAULT FALSE,
    is_multi_review_order               BOOLEAN         NOT NULL DEFAULT FALSE,
    has_answer_before_creation          BOOLEAN         NOT NULL DEFAULT FALSE,
    is_created_before_purchase          BOOLEAN         NOT NULL DEFAULT FALSE,
    is_created_before_delivery          BOOLEAN         NOT NULL DEFAULT FALSE,
    PRIMARY KEY (review_id, order_id),
    CONSTRAINT chk_fact_rev_score CHECK (review_score BETWEEN 1 AND 5)
);

COMMENT ON TABLE dw.fact_orders IS 'Order header & delivery SLA fact (1 row / order_id). Holds historical order-time geography.';
COMMENT ON TABLE dw.fact_order_items IS 'Merchandise & freight line-item fact (1 row / order_id + order_item_id). Primary GMV source.';
COMMENT ON TABLE dw.fact_payments IS 'Recorded payment fact (1 row / order_id + payment_sequential). Separate from GMV.';
COMMENT ON TABLE dw.fact_reviews IS 'Review-order fact (1 row / review_id + order_id). Free-text stays in staging.reviews.';
