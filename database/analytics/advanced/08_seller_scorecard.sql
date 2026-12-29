-- ============================================================================
-- CommerceIQ — database/analytics/advanced/08_seller_scorecard.sql
-- Purpose : Comprehensive seller scorecard separating commercial GMV (all orders)
--           from operational SLA & review metrics (STRICTLY single-seller subset!).
-- ============================================================================

CREATE OR REPLACE VIEW analytics.v_seller_scorecard AS
WITH commercial AS (
    SELECT
        i.seller_id,
        s.seller_city,
        s.seller_state,
        s.seller_macro_region,
        COUNT(*)::integer                                   AS items_sold,
        COUNT(DISTINCT i.order_id)::integer                 AS distinct_delivered_orders,
        COUNT(DISTINCT p.category_english)::integer         AS distinct_categories_sold,
        SUM(i.price)::NUMERIC(14, 2)                        AS delivered_gmv_brl,
        SUM(i.freight_value)::NUMERIC(14, 2)                AS delivered_freight_brl,
        ROUND(AVG(i.price)::NUMERIC, 2)                     AS avg_item_price_brl,
        ROUND(
            100.0 * SUM(i.freight_value) / NULLIF(SUM(i.price), 0),
            2
        )                                                   AS freight_to_gmv_pct,
        COUNT(*) FILTER (WHERE i.is_shipping_limit_outlier)::integer AS shipping_limit_outlier_items
    FROM dw.fact_order_items i
    JOIN dw.dim_sellers s ON s.seller_id = i.seller_id
    JOIN dw.dim_products p ON p.product_id = i.product_id
    WHERE i.order_status = 'delivered'
    GROUP BY i.seller_id, s.seller_city, s.seller_state, s.seller_macro_region
),
single_seller_orders AS (
    SELECT
        i.order_id,
        MIN(i.seller_id) AS seller_id
    FROM dw.fact_order_items i
    WHERE i.order_status = 'delivered'
    GROUP BY i.order_id
    HAVING COUNT(DISTINCT i.seller_id) = 1                  -- strictly single-seller orders ONLY
),
ops_single_seller AS (
    SELECT
        ss.seller_id,
        COUNT(*)::integer                                                                   AS single_seller_delivered_orders,
        COUNT(*) FILTER (WHERE os.is_eligible_for_delivery_kpi)::integer                    AS single_seller_sla_eligible_orders,
        COUNT(*) FILTER (WHERE os.is_late_delivery = TRUE)::integer                         AS single_seller_late_orders,
        ROUND(
            100.0 * COUNT(*) FILTER (WHERE os.is_late_delivery = TRUE)
            / NULLIF(COUNT(*) FILTER (WHERE os.is_eligible_for_delivery_kpi), 0),
            2
        )                                                                                   AS single_seller_late_rate_pct,
        ROUND(
            AVG(os.delivery_duration_days) FILTER (WHERE os.is_eligible_for_delivery_kpi)::NUMERIC,
            2
        )                                                                                   AS single_seller_avg_delivery_days,
        COUNT(*) FILTER (WHERE os.is_reviewed_order)::integer                               AS single_seller_reviewed_orders,
        ROUND(AVG(os.order_avg_review_score) FILTER (WHERE os.is_reviewed_order)::NUMERIC, 3)
                                                                                            AS single_seller_avg_review_score
    FROM single_seller_orders ss
    JOIN analytics.v_order_summary os ON os.order_id = ss.order_id
    GROUP BY ss.seller_id
)
SELECT
    RANK() OVER (ORDER BY c.delivered_gmv_brl DESC)                                         AS gmv_rank,
    c.seller_id,
    c.seller_city,
    c.seller_state,
    c.seller_macro_region,
    c.delivered_gmv_brl,
    c.delivered_freight_brl,
    c.freight_to_gmv_pct,
    c.items_sold,
    c.distinct_delivered_orders,
    c.distinct_categories_sold,
    c.avg_item_price_brl,
    c.shipping_limit_outlier_items,
    ROUND(100.0 * c.delivered_gmv_brl / NULLIF(SUM(c.delivered_gmv_brl) OVER (), 0), 4)     AS gmv_share_pct,
    COALESCE(o.single_seller_delivered_orders, 0)                                           AS single_seller_delivered_orders,
    COALESCE(o.single_seller_sla_eligible_orders, 0)                                        AS single_seller_sla_eligible_orders,
    (COALESCE(o.single_seller_sla_eligible_orders, 0) >= 30)                                AS meets_min_sla_sample_30,
    COALESCE(o.single_seller_late_orders, 0)                                                AS single_seller_late_orders,
    o.single_seller_late_rate_pct,
    o.single_seller_avg_delivery_days,
    COALESCE(o.single_seller_reviewed_orders, 0)                                            AS single_seller_reviewed_orders,
    o.single_seller_avg_review_score
FROM commercial c
LEFT JOIN ops_single_seller o ON o.seller_id = c.seller_id
ORDER BY gmv_rank, c.seller_id;

COMMENT ON VIEW analytics.v_seller_scorecard IS
    'Seller scorecard: commercial GMV uses all delivered items; SLA & review metrics strictly use single-seller orders (min n=30 flag).';
