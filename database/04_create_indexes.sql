-- ============================================================================
-- CommerceIQ — 04_create_indexes.sql
-- Purpose : Purposeful analytical & FK indexes for schema `dw`.
-- Notes   : Avoids duplicating indexes already created by PRIMARY KEY / UNIQUE
--           constraints (e.g., order_id PK, customer_id UNIQUE, etc.).
--           No staging indexes except lightweight lookup support where needed.
-- ============================================================================

-- Staging helper indexes (speeds Phase 5 ETL joins)
CREATE INDEX IF NOT EXISTS idx_stg_customers_unique_id
    ON staging.customers (customer_unique_id);
CREATE INDEX IF NOT EXISTS idx_stg_geo_zip
    ON staging.geolocation (geolocation_zip_code_prefix);

-- dw.fact_orders (99,441 rows)
CREATE INDEX IF NOT EXISTS idx_fact_orders_customer_unique
    ON dw.fact_orders (customer_unique_id);
CREATE INDEX IF NOT EXISTS idx_fact_orders_purchase_date
    ON dw.fact_orders (purchase_date_key);
CREATE INDEX IF NOT EXISTS idx_fact_orders_status
    ON dw.fact_orders (order_status);
CREATE INDEX IF NOT EXISTS idx_fact_orders_geo_zip
    ON dw.fact_orders (order_zip_code_prefix);
CREATE INDEX IF NOT EXISTS idx_fact_orders_state
    ON dw.fact_orders (order_state);
CREATE INDEX IF NOT EXISTS idx_fact_orders_delivered_date
    ON dw.fact_orders (delivered_date_key)
    WHERE delivered_date_key IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_fact_orders_status_date
    ON dw.fact_orders (order_status, purchase_date_key);

-- dw.fact_order_items (112,650 rows; PK already covers (order_id, order_item_id))
CREATE INDEX IF NOT EXISTS idx_fact_items_product
    ON dw.fact_order_items (product_id);
CREATE INDEX IF NOT EXISTS idx_fact_items_seller
    ON dw.fact_order_items (seller_id);
CREATE INDEX IF NOT EXISTS idx_fact_items_customer_unique
    ON dw.fact_order_items (customer_unique_id);
CREATE INDEX IF NOT EXISTS idx_fact_items_purchase_date
    ON dw.fact_order_items (purchase_date_key);
CREATE INDEX IF NOT EXISTS idx_fact_items_status_date
    ON dw.fact_order_items (order_status, purchase_date_key);
CREATE INDEX IF NOT EXISTS idx_fact_items_geo_zip
    ON dw.fact_order_items (order_zip_code_prefix);

-- dw.fact_payments (103,886 rows; PK already covers (order_id, payment_sequential))
CREATE INDEX IF NOT EXISTS idx_fact_payments_purchase_date
    ON dw.fact_payments (purchase_date_key);
CREATE INDEX IF NOT EXISTS idx_fact_payments_customer_unique
    ON dw.fact_payments (customer_unique_id);
CREATE INDEX IF NOT EXISTS idx_fact_payments_type
    ON dw.fact_payments (payment_type);
CREATE INDEX IF NOT EXISTS idx_fact_payments_status
    ON dw.fact_payments (order_status);

-- dw.fact_reviews (99,224 rows; PK already covers (review_id, order_id))
CREATE INDEX IF NOT EXISTS idx_fact_reviews_order_id
    ON dw.fact_reviews (order_id);
CREATE INDEX IF NOT EXISTS idx_fact_reviews_creation_date
    ON dw.fact_reviews (review_creation_date_key);
CREATE INDEX IF NOT EXISTS idx_fact_reviews_purchase_date
    ON dw.fact_reviews (purchase_date_key);
CREATE INDEX IF NOT EXISTS idx_fact_reviews_score
    ON dw.fact_reviews (review_score);

-- Dimension filtering indexes
CREATE INDEX IF NOT EXISTS idx_dim_products_category_en
    ON dw.dim_products (category_english);
CREATE INDEX IF NOT EXISTS idx_dim_sellers_state
    ON dw.dim_sellers (seller_state);
CREATE INDEX IF NOT EXISTS idx_dim_geo_state_region
    ON dw.dim_geography (representative_state, macro_region);
CREATE INDEX IF NOT EXISTS idx_dim_date_year_month
    ON dw.dim_date (year_month);
