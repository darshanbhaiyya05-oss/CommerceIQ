-- ============================================================================
-- CommerceIQ — database/powerbi/02_create_bi_views.sql
-- Purpose : Lean, BI-optimized views propagating VERIFIED historical order-time
--           customer geography (order_state / order_macro_region) safely via
--           many-to-one joins to dw.fact_orders. Excludes free-text reviews and
--           unused staging columns to minimize Power BI Import memory usage.
-- Safety  : Read-only views in schema `analytics`. Zero modification to `dw`.
-- ============================================================================

-- 1. Conformed Historical Customer State Geography Dimension (27 rows)
--    Single-direction 1:* filter to ALL 4 facts via order_state!
--    NEVER uses latest customer location or conflicting zip-prefix state.
CREATE OR REPLACE VIEW analytics.v_bi_dim_order_geo AS
WITH state_coords AS (
    SELECT
        representative_state AS order_state,
        AVG(median_lat)::DOUBLE PRECISION AS state_lat,
        AVG(median_lng)::DOUBLE PRECISION AS state_lng
    FROM dw.dim_geography
    WHERE has_coordinates = TRUE
      AND has_state_conflict = FALSE
    GROUP BY representative_state
),
distinct_states AS (
    SELECT DISTINCT order_state, order_macro_region
    FROM dw.fact_orders
)
SELECT
    ds.order_state,
    ds.order_macro_region,
    CASE ds.order_state
        WHEN 'AC' THEN 'Acre'
        WHEN 'AL' THEN 'Alagoas'
        WHEN 'AP' THEN 'Amapa'
        WHEN 'AM' THEN 'Amazonas'
        WHEN 'BA' THEN 'Bahia'
        WHEN 'CE' THEN 'Ceara'
        WHEN 'DF' THEN 'Distrito Federal'
        WHEN 'ES' THEN 'Espirito Santo'
        WHEN 'GO' THEN 'Goias'
        WHEN 'MA' THEN 'Maranhao'
        WHEN 'MT' THEN 'Mato Grosso'
        WHEN 'MS' THEN 'Mato Grosso do Sul'
        WHEN 'MG' THEN 'Minas Gerais'
        WHEN 'PA' THEN 'Para'
        WHEN 'PB' THEN 'Paraiba'
        WHEN 'PR' THEN 'Parana'
        WHEN 'PE' THEN 'Pernambuco'
        WHEN 'PI' THEN 'Piaui'
        WHEN 'RJ' THEN 'Rio de Janeiro'
        WHEN 'RN' THEN 'Rio Grande do Norte'
        WHEN 'RS' THEN 'Rio Grande do Sul'
        WHEN 'RO' THEN 'Rondonia'
        WHEN 'RR' THEN 'Roraima'
        WHEN 'SC' THEN 'Santa Catarina'
        WHEN 'SP' THEN 'Sao Paulo'
        WHEN 'SE' THEN 'Sergipe'
        WHEN 'TO' THEN 'Tocantins'
    END                                                             AS state_name,
    'Brazil'                                                        AS country_name,
    ROUND(sc.state_lat::NUMERIC, 4)::DOUBLE PRECISION               AS state_lat,
    ROUND(sc.state_lng::NUMERIC, 4)::DOUBLE PRECISION               AS state_lng
FROM distinct_states ds
LEFT JOIN state_coords sc
  ON sc.order_state = ds.order_state
ORDER BY ds.order_state;

-- 2. DimCustomer enriched with FIXED 2018-10-18 RFM-inspired snapshot (96,096 rows)
--    Delivered customers (93,358) retain exact Phase 7 segments (sort 1..6).
--    Non-delivered customers (2,738) tagged explicitly (sort 7) to preserve FK integrity.
CREATE OR REPLACE VIEW analytics.v_bi_dim_customer AS
SELECT
    c.customer_unique_id,
    c.first_purchase_date_key,
    c.latest_purchase_date_key,
    c.latest_state,
    c.latest_macro_region,
    c.total_orders_all,
    c.has_multiple_zips,
    c.has_multiple_cities,
    c.has_multiple_states,
    COALESCE(cs.delivered_orders, 0)                                AS delivered_orders_snapshot,
    COALESCE(cs.distinct_purchase_days, 0)                          AS distinct_purchase_days_snapshot,
    COALESCE(cs.is_repeat_by_order_id, FALSE)                       AS is_repeat_by_order_id_snapshot,
    COALESCE(cs.is_repeat_by_purchase_day, FALSE)                   AS is_repeat_by_day_snapshot,
    cs.recency_days                                                 AS recency_days_snapshot,
    cs.observed_gmv_brl                                             AS observed_gmv_brl_snapshot,
    cs.recency_tier                                                 AS recency_tier_snapshot,
    cs.frequency_tier                                               AS frequency_tier_snapshot,
    cs.monetary_tier                                                AS monetary_tier_snapshot,
    COALESCE(cs.customer_segment, 'No Delivered Order')             AS customer_segment_snapshot,
    COALESCE(cs.segment_sort_order, 7)::SMALLINT                    AS segment_sort_order_snapshot
FROM dw.dim_customers c
LEFT JOIN analytics.v_customer_segments cs
  ON cs.customer_unique_id = c.customer_unique_id;

-- 3. Lean FactOrders (99,441 rows — 1 row / order_id)
CREATE OR REPLACE VIEW analytics.v_bi_fact_orders AS
WITH seller_cnt AS (
    SELECT
        order_id,
        COUNT(DISTINCT seller_id)::integer AS distinct_sellers
    FROM dw.fact_order_items
    GROUP BY order_id
)
SELECT
    fo.order_id,
    fo.customer_unique_id,
    fo.order_status,
    fo.order_state,
    fo.order_macro_region,
    fo.purchase_date_key,
    fo.delivered_date_key,
    fo.estimated_date_key,
    fo.delivery_duration_days,
    fo.is_eligible_for_delivery_kpi,
    fo.is_late_delivery,                                            -- primary calendar-date SLA
    fo.is_late_delivery_exact_ts,                                   -- sensitivity only
    fo.has_chronological_anomaly,
    fo.is_complete_reporting_month,
    fo.is_yoy_comparable_month,
    COALESCE(sc.distinct_sellers, 0)                                AS distinct_sellers,
    (COALESCE(sc.distinct_sellers, 0) = 1)                          AS is_single_seller_order
FROM dw.fact_orders fo
LEFT JOIN seller_cnt sc
  ON sc.order_id = fo.order_id;

-- 4. Lean FactOrderItems with historical order_state (112,650 rows — many-to-one safe!)
CREATE OR REPLACE VIEW analytics.v_bi_fact_order_items AS
WITH single_flag AS (
    SELECT
        order_id,
        (COUNT(DISTINCT seller_id) = 1) AS is_single_seller_order
    FROM dw.fact_order_items
    GROUP BY order_id
)
SELECT
    i.order_id,
    i.order_item_id,
    i.product_id,
    i.seller_id,
    i.customer_unique_id,
    i.order_status,
    fo.order_state,
    fo.order_macro_region,
    i.purchase_date_key,
    i.price,
    i.freight_value,
    (i.price + i.freight_value)::NUMERIC(12, 2)                     AS gross_item_value,
    i.is_shipping_limit_outlier,
    sf.is_single_seller_order
FROM dw.fact_order_items i
JOIN dw.fact_orders fo
  ON fo.order_id = i.order_id
JOIN single_flag sf
  ON sf.order_id = i.order_id;

-- 5. Lean FactPayments with historical order_state (103,886 rows — many-to-one safe!)
CREATE OR REPLACE VIEW analytics.v_bi_fact_payments AS
SELECT
    p.order_id,
    p.payment_sequential,
    p.customer_unique_id,
    p.order_status,
    fo.order_state,
    fo.order_macro_region,
    p.purchase_date_key,
    p.payment_type,
    p.payment_installments,
    p.payment_value,
    p.is_zero_payment,
    p.is_split_payment_order
FROM dw.fact_payments p
JOIN dw.fact_orders fo
  ON fo.order_id = p.order_id;

-- 6. Lean FactReviews with historical order_state & SLA flag (99,224 rows — NO free text!)
CREATE OR REPLACE VIEW analytics.v_bi_fact_reviews AS
SELECT
    r.review_id,
    r.order_id,
    r.customer_unique_id,
    r.order_status,
    fo.order_state,
    fo.order_macro_region,
    r.purchase_date_key,
    r.review_creation_date_key,
    r.review_score,
    r.review_response_hours,
    r.is_shared_review_id,
    r.is_multi_review_order,
    fo.is_eligible_for_delivery_kpi,
    fo.is_late_delivery
FROM dw.fact_reviews r
JOIN dw.fact_orders fo
  ON fo.order_id = r.order_id;

COMMENT ON VIEW analytics.v_bi_dim_order_geo IS '27-row historical order-time state dimension for consistent Power BI geographic filtering.';
COMMENT ON VIEW analytics.v_bi_dim_customer IS '96,096-row persistent customer dimension joined to fixed 2018-10-18 RFM snapshot.';
COMMENT ON VIEW analytics.v_bi_fact_orders IS 'Lean Power BI order-grain fact (99,441 rows) with single-seller flag.';
COMMENT ON VIEW analytics.v_bi_fact_order_items IS 'Lean Power BI line-item fact (112,650 rows) inheriting historical order_state.';
COMMENT ON VIEW analytics.v_bi_fact_payments IS 'Lean Power BI payment fact (103,886 rows) inheriting historical order_state.';
COMMENT ON VIEW analytics.v_bi_fact_reviews IS 'Lean Power BI review fact (99,224 rows) inheriting historical order_state and SLA flags; zero free text.';
