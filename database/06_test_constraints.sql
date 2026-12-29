-- ============================================================================
-- CommerceIQ — 06_test_constraints.sql
-- Purpose : Isolated transactional fixture tests validating:
--             1. Primary key uniqueness
--             2. Foreign key enforcement
--             3. Composite key uniqueness (review_id, order_id)
--             4. 5-digit zip-code format validation
--             5. Exact NUMERIC(12,2) financial precision (0.10 + 0.20 = 0.30)
--             6. Nullable three-state SLA flags
--             7. Expected domain CHECK violations (review_score=6, price=0)
--           ALWAYS rolls back — leaves every production table completely empty!
-- ============================================================================

BEGIN;

-- Valid minimal conformed dimension rows
INSERT INTO dw.dim_date (
    date_key, year_num, quarter_num, year_quarter, month_num, month_name,
    month_short, year_month, week_of_year, day_of_month, day_of_week_iso,
    day_name, is_weekend, is_complete_reporting_month, is_yoy_comparable_month
) VALUES (
    '2018-05-10', 2018, 2, '2018-Q2', 5, 'May', 'May', '2018-05',
    19, 10, 4, 'Thursday', FALSE, TRUE, TRUE
);

INSERT INTO dw.dim_order_status VALUES
    ('delivered', 'Completed', TRUE, FALSE, FALSE, TRUE, 1),
    ('canceled',  'Failed',    FALSE, TRUE, FALSE, FALSE, 7);

INSERT INTO dw.dim_geography (
    zip_code_prefix, representative_city, representative_state, macro_region,
    median_lat, median_lng, valid_coord_count, total_obs_count, source_status
) VALUES ('01037', 'sao paulo', 'SP', 'Southeast', -23.5456, -46.6393, 1, 1, 'geolocation');

INSERT INTO dw.dim_customers (
    customer_unique_id, first_purchase_date_key, latest_purchase_date_key,
    latest_zip_code_prefix, latest_city, latest_state, latest_macro_region, total_orders_all
) VALUES ('cust_uniq_test_1', '2018-05-10', '2018-05-10', '01037', 'sao paulo', 'SP', 'Southeast', 1);

INSERT INTO dw.dim_products (
    product_id, product_category_name, category_english, translation_source, product_weight_g, is_invalid_weight
) VALUES ('prod_test_1', 'unknown', 'Unknown', 'system_unknown', 0.00, TRUE);  -- verifies 0g weight preserved

INSERT INTO dw.dim_sellers (
    seller_id, seller_zip_code_prefix, seller_city, seller_state, seller_macro_region
) VALUES ('sell_test_1', '01037', 'sao paulo', 'SP', 'Southeast');

-- Valid order with NULL SLA flags when ineligible (canceled)
INSERT INTO dw.fact_orders (
    order_id, customer_id, customer_unique_id, order_status,
    order_zip_code_prefix, order_city, order_state, order_macro_region,
    purchase_date_key, estimated_date_key,
    order_purchase_timestamp, order_estimated_delivery_date,
    is_eligible_for_delivery_kpi, is_late_delivery, is_late_delivery_exact_ts,
    is_complete_reporting_month, is_yoy_comparable_month
) VALUES (
    'ord_test_1', 'cust_ord_1', 'cust_uniq_test_1', 'canceled',
    '01037', 'sao paulo', 'SP', 'Southeast',
    '2018-05-10', '2018-05-10',
    '2018-05-10 10:00:00', '2018-05-10 00:00:00',
    FALSE, NULL, NULL, TRUE, TRUE
);

-- Valid items testing exact NUMERIC(12,2) arithmetic (0.10 + 0.20 = 0.30)
INSERT INTO dw.fact_order_items (
    order_id, order_item_id, product_id, seller_id, customer_unique_id,
    order_status, order_zip_code_prefix, purchase_date_key, shipping_limit_date,
    price, freight_value, shipping_limit_gap_days
) VALUES
    ('ord_test_1', 1, 'prod_test_1', 'sell_test_1', 'cust_uniq_test_1', 'canceled', '01037', '2018-05-10', '2018-05-15 00:00:00', 0.10, 0.00, 5.00),
    ('ord_test_1', 2, 'prod_test_1', 'sell_test_1', 'cust_uniq_test_1', 'canceled', '01037', '2018-05-10', '2018-05-15 00:00:00', 0.20, 0.00, 5.00);

-- Valid review row (composite key base)
INSERT INTO dw.fact_reviews (
    review_id, order_id, customer_unique_id, order_status, order_zip_code_prefix,
    purchase_date_key, review_creation_date_key, review_answer_date_key,
    review_score, review_creation_date, review_answer_timestamp, review_response_hours
) VALUES (
    'rev_test_1', 'ord_test_1', 'cust_uniq_test_1', 'canceled', '01037',
    '2018-05-10', '2018-05-10', '2018-05-10',
    5, '2018-05-10 12:00:00', '2018-05-10 13:00:00', 1.00
);

DO $$
DECLARE
    v_sum NUMERIC(12, 2);
BEGIN
    -- 1. Primary key enforcement
    BEGIN
        INSERT INTO dw.dim_geography (
            zip_code_prefix, representative_city, representative_state, macro_region, source_status
        ) VALUES ('01037', 'sao paulo', 'SP', 'Southeast', 'geolocation');
        RAISE EXCEPTION 'TEST FAILED: duplicate PK accepted';
    EXCEPTION WHEN unique_violation THEN
        RAISE NOTICE '[PASS] 1. PK uniqueness enforced on dw.dim_geography';
    END;

    -- 2. Foreign key enforcement
    BEGIN
        INSERT INTO dw.fact_order_items (
            order_id, order_item_id, product_id, seller_id, customer_unique_id,
            order_status, order_zip_code_prefix, purchase_date_key, shipping_limit_date,
            price, freight_value, shipping_limit_gap_days
        ) VALUES (
            'nonexistent_ord', 1, 'prod_test_1', 'sell_test_1', 'cust_uniq_test_1',
            'canceled', '01037', '2018-05-10', '2018-05-15 00:00:00',
            10.00, 5.00, 5.00
        );
        RAISE EXCEPTION 'TEST FAILED: orphan FK order_id accepted';
    EXCEPTION WHEN foreign_key_violation THEN
        RAISE NOTICE '[PASS] 2. FK enforcement rejected orphan order_id on dw.fact_order_items';
    END;

    -- 3. Composite key uniqueness on dw.fact_reviews
    BEGIN
        INSERT INTO dw.fact_reviews (
            review_id, order_id, customer_unique_id, order_status, order_zip_code_prefix,
            purchase_date_key, review_creation_date_key, review_answer_date_key,
            review_score, review_creation_date, review_answer_timestamp, review_response_hours
        ) VALUES (
            'rev_test_1', 'ord_test_1', 'cust_uniq_test_1', 'canceled', '01037',
            '2018-05-10', '2018-05-10', '2018-05-10',
            4, '2018-05-10 14:00:00', '2018-05-10 15:00:00', 1.00
        );
        RAISE EXCEPTION 'TEST FAILED: duplicate composite key (review_id, order_id) accepted';
    EXCEPTION WHEN unique_violation THEN
        RAISE NOTICE '[PASS] 3. Composite PK enforced on dw.fact_reviews(review_id, order_id)';
    END;

    -- 4. Zip-code format validation
    BEGIN
        INSERT INTO dw.dim_geography (
            zip_code_prefix, representative_city, representative_state, macro_region, source_status
        ) VALUES ('1037', 'sao paulo', 'SP', 'Southeast', 'geolocation');
        RAISE EXCEPTION 'TEST FAILED: 4-digit zip accepted';
    EXCEPTION WHEN check_violation THEN
        RAISE NOTICE '[PASS] 4. chk_dim_geo_zip rejected 4-digit zip';
    END;

    -- 5. Exact NUMERIC(12,2) financial precision
    SELECT SUM(price) INTO v_sum FROM dw.fact_order_items WHERE order_id = 'ord_test_1';
    IF v_sum <> 0.30 THEN
        RAISE EXCEPTION 'TEST FAILED: expected exact 0.30, got %', v_sum;
    END IF;
    RAISE NOTICE '[PASS] 5. Exact NUMERIC(12,2) financial sum verified: 0.10 + 0.20 = %', v_sum;

    -- 6. Nullable SLA flag enforcement for ineligible order
    BEGIN
        INSERT INTO dw.fact_orders (
            order_id, customer_id, customer_unique_id, order_status,
            order_zip_code_prefix, order_city, order_state, order_macro_region,
            purchase_date_key, estimated_date_key,
            order_purchase_timestamp, order_estimated_delivery_date,
            is_eligible_for_delivery_kpi, is_late_delivery, is_late_delivery_exact_ts,
            is_complete_reporting_month, is_yoy_comparable_month
        ) VALUES (
            'ord_test_bad', 'cust_ord_bad', 'cust_uniq_test_1', 'canceled',
            '01037', 'sao paulo', 'SP', 'Southeast',
            '2018-05-10', '2018-05-10',
            '2018-05-10 10:00:00', '2018-05-10 00:00:00',
            FALSE, FALSE, NULL, TRUE, TRUE
        );
        RAISE EXCEPTION 'TEST FAILED: ineligible order with non-NULL SLA accepted';
    EXCEPTION WHEN check_violation THEN
        RAISE NOTICE '[PASS] 6. chk_fact_orders_sla_null rejected non-NULL SLA on ineligible order';
    END;

    -- 7a. Review score range CHECK
    BEGIN
        INSERT INTO dw.fact_reviews (
            review_id, order_id, customer_unique_id, order_status, order_zip_code_prefix,
            purchase_date_key, review_creation_date_key, review_answer_date_key,
            review_score, review_creation_date, review_answer_timestamp, review_response_hours
        ) VALUES (
            'rev_bad', 'ord_test_1', 'cust_uniq_test_1', 'canceled', '01037',
            '2018-05-10', '2018-05-10', '2018-05-10',
            6, '2018-05-10 12:00:00', '2018-05-10 13:00:00', 1.00
        );
        RAISE EXCEPTION 'TEST FAILED: review_score=6 accepted';
    EXCEPTION WHEN check_violation THEN
        RAISE NOTICE '[PASS] 7a. chk_fact_rev_score rejected score 6';
    END;

    -- 7b. Item price > 0 CHECK
    BEGIN
        INSERT INTO dw.fact_order_items (
            order_id, order_item_id, product_id, seller_id, customer_unique_id,
            order_status, order_zip_code_prefix, purchase_date_key, shipping_limit_date,
            price, freight_value, shipping_limit_gap_days
        ) VALUES (
            'ord_test_1', 3, 'prod_test_1', 'sell_test_1', 'cust_uniq_test_1',
            'canceled', '01037', '2018-05-10', '2018-05-15 00:00:00',
            0.00, 10.00, 5.00
        );
        RAISE EXCEPTION 'TEST FAILED: price=0 accepted';
    EXCEPTION WHEN check_violation THEN
        RAISE NOTICE '[PASS] 7b. chk_fact_items_price rejected price=0';
    END;
END $$;

ROLLBACK;
