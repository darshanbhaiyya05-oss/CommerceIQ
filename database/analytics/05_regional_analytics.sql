-- ============================================================================
-- CommerceIQ — database/analytics/05_regional_analytics.sql
-- Purpose : Regional & state-level performance using HISTORICAL order-time
--           customer geography (never latest customer location or geo lookup overrides).
-- ============================================================================

CREATE OR REPLACE VIEW analytics.v_regional_performance AS
WITH sellers_by_region AS (
    SELECT seller_macro_region AS macro_region, COUNT(*)::integer AS seller_count
    FROM dw.dim_sellers
    GROUP BY seller_macro_region
)
SELECT
    os.order_macro_region                                                                   AS macro_region,
    COUNT(*)::integer                                                                       AS total_orders,
    COUNT(*) FILTER (WHERE os.is_delivered)::integer                                        AS delivered_orders,
    COUNT(DISTINCT os.customer_unique_id)::integer                                          AS unique_customers_all,
    COUNT(DISTINCT os.customer_unique_id) FILTER (WHERE os.is_delivered)::integer           AS unique_customers_delivered,
    COALESCE(SUM(os.merchandise_value) FILTER (WHERE os.is_delivered), 0)::NUMERIC(14, 2)   AS delivered_gmv_brl,
    COALESCE(SUM(os.freight_value) FILTER (WHERE os.is_delivered), 0)::NUMERIC(14, 2)       AS delivered_freight_brl,
    ROUND(
        100.0 * COALESCE(SUM(os.merchandise_value) FILTER (WHERE os.is_delivered), 0)
        / NULLIF(SUM(COALESCE(SUM(os.merchandise_value) FILTER (WHERE os.is_delivered), 0)) OVER (), 0),
        2
    )                                                                                       AS gmv_share_pct,
    ROUND(
        COALESCE(SUM(os.merchandise_value) FILTER (WHERE os.is_delivered), 0)
        / NULLIF(COUNT(*) FILTER (WHERE os.is_delivered), 0),
        2
    )                                                                                       AS delivered_aov_gmv_brl,
    ROUND(100.0 * COUNT(*) FILTER (WHERE os.is_delivered) / NULLIF(COUNT(*), 0), 2)         AS completion_rate_pct,
    COUNT(*) FILTER (WHERE os.is_eligible_for_delivery_kpi)::integer                        AS sla_eligible_orders,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE os.is_late_delivery = TRUE)
        / NULLIF(COUNT(*) FILTER (WHERE os.is_eligible_for_delivery_kpi), 0),
        2
    )                                                                                       AS late_delivery_rate_pct,
    ROUND(
        AVG(os.delivery_duration_days) FILTER (WHERE os.is_eligible_for_delivery_kpi)::NUMERIC,
        2
    )                                                                                       AS avg_delivery_duration_days,
    COALESCE(sr.seller_count, 0)                                                            AS seller_count
FROM analytics.v_order_summary os
LEFT JOIN sellers_by_region sr
  ON sr.macro_region = os.order_macro_region
GROUP BY os.order_macro_region, sr.seller_count
ORDER BY delivered_gmv_brl DESC;

CREATE OR REPLACE VIEW analytics.v_state_performance AS
WITH sellers_by_state AS (
    SELECT seller_state AS state_code, COUNT(*)::integer AS seller_count
    FROM dw.dim_sellers
    GROUP BY seller_state
)
SELECT
    os.order_state                                                                          AS state_code,
    os.order_macro_region                                                                   AS macro_region,
    COUNT(*)::integer                                                                       AS total_orders,
    COUNT(*) FILTER (WHERE os.is_delivered)::integer                                        AS delivered_orders,
    COUNT(DISTINCT os.customer_unique_id)::integer                                          AS unique_customers_all,
    COUNT(DISTINCT os.customer_unique_id) FILTER (WHERE os.is_delivered)::integer           AS unique_customers_delivered,
    COALESCE(SUM(os.merchandise_value) FILTER (WHERE os.is_delivered), 0)::NUMERIC(14, 2)   AS delivered_gmv_brl,
    COALESCE(SUM(os.freight_value) FILTER (WHERE os.is_delivered), 0)::NUMERIC(14, 2)       AS delivered_freight_brl,
    ROUND(
        100.0 * COALESCE(SUM(os.merchandise_value) FILTER (WHERE os.is_delivered), 0)
        / NULLIF(SUM(COALESCE(SUM(os.merchandise_value) FILTER (WHERE os.is_delivered), 0)) OVER (), 0),
        2
    )                                                                                       AS gmv_share_pct,
    ROUND(
        COALESCE(SUM(os.merchandise_value) FILTER (WHERE os.is_delivered), 0)
        / NULLIF(COUNT(*) FILTER (WHERE os.is_delivered), 0),
        2
    )                                                                                       AS delivered_aov_gmv_brl,
    ROUND(100.0 * COUNT(*) FILTER (WHERE os.is_delivered) / NULLIF(COUNT(*), 0), 2)         AS completion_rate_pct,
    COUNT(*) FILTER (WHERE os.is_eligible_for_delivery_kpi)::integer                        AS sla_eligible_orders,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE os.is_late_delivery = TRUE)
        / NULLIF(COUNT(*) FILTER (WHERE os.is_eligible_for_delivery_kpi), 0),
        2
    )                                                                                       AS late_delivery_rate_pct,
    ROUND(
        AVG(os.delivery_duration_days) FILTER (WHERE os.is_eligible_for_delivery_kpi)::NUMERIC,
        2
    )                                                                                       AS avg_delivery_duration_days,
    COALESCE(ss.seller_count, 0)                                                            AS seller_count
FROM analytics.v_order_summary os
LEFT JOIN sellers_by_state ss
  ON ss.state_code = os.order_state
GROUP BY os.order_state, os.order_macro_region, ss.seller_count
ORDER BY delivered_gmv_brl DESC;

COMMENT ON VIEW analytics.v_regional_performance IS 'IBGE 5-region KPIs using historical order-time customer geography; seller_count shown separately.';
COMMENT ON VIEW analytics.v_state_performance IS '27-state KPIs using source order_state (no population normalization available).';
