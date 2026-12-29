-- ============================================================================
-- CommerceIQ — database/analytics/01_order_summary.sql
-- Purpose : Safe, fan-out-free order-level analytical view (1 row / order_id = 99,441).
-- Safety  : Pre-aggregates items, payments, and reviews inside separate CTEs
--           before LEFT JOINing onto dw.fact_orders. Never joins child facts directly.
-- ============================================================================

CREATE OR REPLACE VIEW analytics.v_order_summary AS
WITH items_by_order AS (
    SELECT
        order_id,
        COUNT(*)::integer                               AS item_count,
        COUNT(DISTINCT product_id)::integer             AS distinct_products,
        COUNT(DISTINCT seller_id)::integer              AS distinct_sellers,
        SUM(price)::NUMERIC(14, 2)                      AS merchandise_value,
        SUM(freight_value)::NUMERIC(14, 2)              AS freight_value,
        SUM(price + freight_value)::NUMERIC(14, 2)      AS gross_order_value,
        BOOL_OR(is_shipping_limit_outlier)              AS has_shipping_limit_outlier
    FROM dw.fact_order_items
    GROUP BY order_id
),
payments_by_order AS (
    SELECT
        order_id,
        COUNT(*)::integer                               AS payment_record_count,
        SUM(payment_value)::NUMERIC(14, 2)              AS recorded_payment_value,
        MAX(payment_installments)::smallint             AS max_installments,
        BOOL_OR(is_zero_payment)                        AS has_zero_payment_row,
        BOOL_OR(is_undefined_payment_type)              AS has_undefined_payment_type,
        BOOL_OR(is_split_payment_order)                 AS is_split_payment_order
    FROM dw.fact_payments
    GROUP BY order_id
),
reviews_by_order AS (
    SELECT
        order_id,
        COUNT(*)::integer                               AS review_record_count,
        ROUND(AVG(review_score)::NUMERIC, 4)            AS order_avg_review_score,
        MIN(review_score)::smallint                     AS order_min_review_score,
        MAX(review_score)::smallint                     AS order_max_review_score,
        BOOL_OR(is_shared_review_id)                    AS has_shared_review_id,
        BOOL_OR(is_multi_review_order)                  AS is_multi_review_order
    FROM dw.fact_reviews
    GROUP BY order_id
)
SELECT
    fo.order_id,
    fo.customer_id,
    fo.customer_unique_id,
    fo.purchase_date_key,
    d.year_num                                          AS purchase_year,
    d.year_quarter                                      AS purchase_quarter,
    d.year_month                                        AS purchase_year_month,
    fo.order_status,
    os.status_group,
    os.is_delivered,
    os.is_canceled,
    os.is_unavailable,
    os.is_gmv_eligible,
    -- Historical order-time customer geography (NOT latest customer location)
    fo.order_zip_code_prefix,
    fo.order_city,
    fo.order_state,
    fo.order_macro_region,
    -- Item aggregates (NULL-safe counts; preserve missing-item flag explicitly)
    (i.order_id IS NOT NULL)                            AS has_item_record,
    COALESCE(i.item_count, 0)                           AS item_count,
    COALESCE(i.distinct_products, 0)                    AS distinct_products,
    COALESCE(i.distinct_sellers, 0)                     AS distinct_sellers,
    (COALESCE(i.distinct_sellers, 0) > 1)               AS is_multi_seller_order,
    i.merchandise_value,
    i.freight_value,
    i.gross_order_value,
    COALESCE(i.has_shipping_limit_outlier, FALSE)       AS has_shipping_limit_outlier,
    -- Payment aggregates (distinguish missing payment from confirmed 0.00!)
    (p.order_id IS NOT NULL)                            AS has_payment_record,
    COALESCE(p.payment_record_count, 0)                 AS payment_record_count,
    p.recorded_payment_value,
    p.max_installments,
    COALESCE(p.has_zero_payment_row, FALSE)             AS has_zero_payment_row,
    COALESCE(p.has_undefined_payment_type, FALSE)       AS has_undefined_payment_type,
    COALESCE(p.is_split_payment_order, FALSE)           AS is_split_payment_order,
    -- Review aggregates
    (r.order_id IS NOT NULL)                            AS is_reviewed_order,
    COALESCE(r.review_record_count, 0)                  AS review_record_count,
    r.order_avg_review_score,
    r.order_min_review_score,
    r.order_max_review_score,
    COALESCE(r.has_shared_review_id, FALSE)             AS has_shared_review_id,
    COALESCE(r.is_multi_review_order, FALSE)            AS is_multi_review_order,
    -- Delivery & SLA attributes
    fo.delivered_date_key,
    fo.estimated_date_key,
    fo.delivery_duration_days,
    fo.is_eligible_for_delivery_kpi,
    fo.is_late_delivery,                                -- calendar-date SLA (NULL when ineligible)
    fo.is_late_delivery_exact_ts,                       -- sensitivity SLA
    fo.has_chronological_anomaly,
    fo.is_delivery_outlier_gt_60d,
    -- Reporting-period eligibility
    fo.is_complete_reporting_month,
    fo.is_yoy_comparable_month
FROM dw.fact_orders fo
JOIN dw.dim_date d
  ON d.date_key = fo.purchase_date_key
JOIN dw.dim_order_status os
  ON os.order_status = fo.order_status
LEFT JOIN items_by_order i
  ON i.order_id = fo.order_id
LEFT JOIN payments_by_order p
  ON p.order_id = fo.order_id
LEFT JOIN reviews_by_order r
  ON r.order_id = fo.order_id;

COMMENT ON VIEW analytics.v_order_summary IS
    'Fan-out-free order-level analytical view (1 row per order_id = 99,441). Preserves orders missing items, payments, or reviews.';
