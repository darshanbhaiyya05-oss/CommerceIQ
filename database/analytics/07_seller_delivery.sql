-- ============================================================================
-- CommerceIQ — database/analytics/07_seller_delivery.sql
-- Purpose : Foundational seller GMV ranking & regional/monthly delivery SLA views.
-- Caution : Multi-seller orders are flagged explicitly; do NOT attribute entire
--           order-level delays solely to one seller when distinct_sellers > 1.
-- ============================================================================

CREATE OR REPLACE VIEW analytics.v_seller_performance AS
WITH order_seller_counts AS (
    SELECT order_id, COUNT(DISTINCT seller_id)::integer AS sellers_in_order
    FROM dw.fact_order_items
    GROUP BY order_id
),
seller_agg AS (
    SELECT
        i.seller_id,
        s.seller_city,
        s.seller_state,
        s.seller_macro_region,
        COUNT(*)::integer                                                                   AS items_sold,
        COUNT(DISTINCT i.order_id)::integer                                                 AS distinct_delivered_orders,
        COUNT(DISTINCT i.order_id) FILTER (WHERE osc.sellers_in_order > 1)::integer         AS multi_seller_delivered_orders,
        SUM(i.price)::NUMERIC(14, 2)                                                        AS delivered_gmv_brl,
        SUM(i.freight_value)::NUMERIC(14, 2)                                                AS delivered_freight_brl,
        COUNT(*) FILTER (WHERE i.is_shipping_limit_outlier)::integer                        AS shipping_limit_outlier_items
    FROM dw.fact_order_items i
    JOIN dw.dim_sellers s
      ON s.seller_id = i.seller_id
    JOIN order_seller_counts osc
      ON osc.order_id = i.order_id
    WHERE i.order_status = 'delivered'
    GROUP BY i.seller_id, s.seller_city, s.seller_state, s.seller_macro_region
)
SELECT
    RANK() OVER (ORDER BY delivered_gmv_brl DESC)                                           AS gmv_rank,
    seller_id,
    seller_city,
    seller_state,
    seller_macro_region,
    delivered_gmv_brl,
    delivered_freight_brl,
    items_sold,
    distinct_delivered_orders,                                                              -- non-additive across sellers!
    multi_seller_delivered_orders,
    shipping_limit_outlier_items,
    ROUND(100.0 * delivered_gmv_brl / NULLIF(SUM(delivered_gmv_brl) OVER (), 0), 4)         AS gmv_share_pct,
    ROUND(
        100.0 * SUM(delivered_gmv_brl) OVER (
            ORDER BY delivered_gmv_brl DESC, seller_id ASC
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) / NULLIF(SUM(delivered_gmv_brl) OVER (), 0),
        3
    )                                                                                       AS cumulative_gmv_share_pct
FROM seller_agg
ORDER BY gmv_rank, seller_id;

CREATE OR REPLACE VIEW analytics.v_delivery_performance AS
SELECT
    os.purchase_year_month                                                                  AS year_month,
    os.order_macro_region                                                                   AS macro_region,
    os.is_complete_reporting_month,
    COUNT(*) FILTER (WHERE os.is_eligible_for_delivery_kpi)::integer                        AS sla_eligible_orders,
    COUNT(*) FILTER (WHERE os.is_late_delivery = FALSE)::integer                            AS on_time_orders,
    COUNT(*) FILTER (WHERE os.is_late_delivery = TRUE)::integer                             AS late_orders,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE os.is_late_delivery = TRUE)
        / NULLIF(COUNT(*) FILTER (WHERE os.is_eligible_for_delivery_kpi), 0),
        2
    )                                                                                       AS late_delivery_rate_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE os.is_late_delivery = FALSE)
        / NULLIF(COUNT(*) FILTER (WHERE os.is_eligible_for_delivery_kpi), 0),
        2
    )                                                                                       AS on_time_delivery_rate_pct,
    ROUND(
        AVG(os.delivery_duration_days) FILTER (WHERE os.is_eligible_for_delivery_kpi)::NUMERIC,
        2
    )                                                                                       AS avg_delivery_duration_days,
    ROUND(
        (PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY os.delivery_duration_days)
            FILTER (WHERE os.is_eligible_for_delivery_kpi))::NUMERIC,
        2
    )                                                                                       AS median_delivery_duration_days
FROM analytics.v_order_summary os
GROUP BY os.purchase_year_month, os.order_macro_region, os.is_complete_reporting_month
HAVING COUNT(*) FILTER (WHERE os.is_eligible_for_delivery_kpi) > 0
ORDER BY os.purchase_year_month, os.order_macro_region;

COMMENT ON VIEW analytics.v_seller_performance IS 'Seller delivered GMV, rankings, and multi-seller order flags (distinct orders non-additive).';
COMMENT ON VIEW analytics.v_delivery_performance IS 'Monthly x IBGE region delivery SLA summary (calendar-date SLA; eligible delivered orders only).';
