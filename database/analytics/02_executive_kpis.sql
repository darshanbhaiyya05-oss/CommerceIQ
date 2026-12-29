-- ============================================================================
-- CommerceIQ — database/analytics/02_executive_kpis.sql
-- Purpose : Global reconciled executive KPI summary & order-status breakdown.
-- Filters : Documented explicitly per column (All vs. Delivered vs. SLA-eligible).
-- ============================================================================

CREATE OR REPLACE VIEW analytics.v_executive_kpis AS
WITH buyer_repeat AS (
    SELECT
        customer_unique_id,
        COUNT(*) FILTER (WHERE is_delivered)::integer AS delivered_order_count
    FROM analytics.v_order_summary
    GROUP BY customer_unique_id
)
SELECT
    COUNT(*)::integer                                                                       AS total_orders,
    COUNT(*) FILTER (WHERE os.is_delivered)::integer                                        AS delivered_orders,
    COUNT(*) FILTER (WHERE os.is_canceled)::integer                                         AS canceled_orders,
    COUNT(*) FILTER (WHERE os.is_unavailable)::integer                                      AS unavailable_orders,
    COALESCE(SUM(os.merchandise_value) FILTER (WHERE os.is_delivered), 0)::NUMERIC(14, 2)   AS delivered_merchandise_gmv_brl,
    COALESCE(SUM(os.freight_value) FILTER (WHERE os.is_delivered), 0)::NUMERIC(14, 2)       AS delivered_freight_brl,
    COALESCE(SUM(os.gross_order_value) FILTER (WHERE os.is_delivered), 0)::NUMERIC(14, 2)   AS delivered_gross_order_value_brl,
    COALESCE(SUM(os.recorded_payment_value) FILTER (WHERE os.is_delivered), 0)::NUMERIC(14, 2) AS delivered_recorded_payments_brl,
    COALESCE(SUM(os.merchandise_value), 0)::NUMERIC(14, 2)                                  AS all_orders_merchandise_brl,
    COALESCE(SUM(os.freight_value), 0)::NUMERIC(14, 2)                                      AS all_orders_freight_brl,
    COALESCE(SUM(os.recorded_payment_value), 0)::NUMERIC(14, 2)                             AS all_orders_recorded_payments_brl,
    ROUND(
        COALESCE(SUM(os.merchandise_value) FILTER (WHERE os.is_delivered), 0)
        / NULLIF(COUNT(*) FILTER (WHERE os.is_delivered), 0),
        2
    )                                                                                       AS delivered_aov_gmv_brl,
    COUNT(DISTINCT os.customer_unique_id)::integer                                          AS total_unique_customers,
    COUNT(DISTINCT os.customer_unique_id) FILTER (WHERE os.is_delivered)::integer           AS delivered_unique_customers,
    (SELECT COUNT(*)::integer FROM buyer_repeat WHERE delivered_order_count >= 2)           AS delivered_repeat_customers,
    ROUND(
        100.0 * (SELECT COUNT(*) FROM buyer_repeat WHERE delivered_order_count >= 2)
        / NULLIF(COUNT(DISTINCT os.customer_unique_id) FILTER (WHERE os.is_delivered), 0),
        2
    )                                                                                       AS delivered_repeat_purchase_rate_pct,
    ROUND(100.0 * COUNT(*) FILTER (WHERE os.is_delivered) / NULLIF(COUNT(*), 0), 2)         AS order_completion_rate_pct,
    ROUND(100.0 * COUNT(*) FILTER (WHERE os.is_canceled) / NULLIF(COUNT(*), 0), 2)          AS cancellation_rate_pct,
    ROUND(100.0 * COUNT(*) FILTER (WHERE os.is_unavailable) / NULLIF(COUNT(*), 0), 2)       AS unavailable_order_rate_pct,
    COUNT(*) FILTER (WHERE os.is_eligible_for_delivery_kpi)::integer                        AS sla_eligible_orders,
    COUNT(*) FILTER (WHERE os.is_late_delivery = FALSE)::integer                            AS on_time_delivered_orders,
    COUNT(*) FILTER (WHERE os.is_late_delivery = TRUE)::integer                             AS late_delivered_orders,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE os.is_late_delivery = FALSE)
        / NULLIF(COUNT(*) FILTER (WHERE os.is_eligible_for_delivery_kpi), 0),
        2
    )                                                                                       AS on_time_delivery_rate_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE os.is_late_delivery = TRUE)
        / NULLIF(COUNT(*) FILTER (WHERE os.is_eligible_for_delivery_kpi), 0),
        2
    )                                                                                       AS late_delivery_rate_pct,
    ROUND(
        AVG(os.delivery_duration_days) FILTER (WHERE os.is_eligible_for_delivery_kpi)::NUMERIC,
        2
    )                                                                                       AS avg_delivery_duration_days,
    (SELECT ROUND(AVG(review_score)::NUMERIC, 3) FROM dw.fact_reviews)                      AS avg_review_score_record_grain,
    ROUND(AVG(os.order_avg_review_score) FILTER (WHERE os.is_reviewed_order)::NUMERIC, 3)   AS avg_review_score_order_weighted
FROM analytics.v_order_summary os;

CREATE OR REPLACE VIEW analytics.v_order_status_summary AS
SELECT
    os.order_status,
    os.status_group,
    COUNT(*)::integer                                                                       AS order_count,
    ROUND(100.0 * COUNT(*) / NULLIF(SUM(COUNT(*)) OVER (), 0), 2)                           AS order_share_pct,
    COUNT(*) FILTER (WHERE NOT os.has_item_record)::integer                                 AS orders_without_items,
    COUNT(*) FILTER (WHERE NOT os.has_payment_record)::integer                              AS orders_without_payments,
    COUNT(*) FILTER (WHERE NOT os.is_reviewed_order)::integer                               AS orders_without_reviews,
    COALESCE(SUM(os.merchandise_value), 0)::NUMERIC(14, 2)                                  AS merchandise_value_brl,
    COALESCE(SUM(os.freight_value), 0)::NUMERIC(14, 2)                                      AS freight_value_brl,
    COALESCE(SUM(os.recorded_payment_value), 0)::NUMERIC(14, 2)                             AS recorded_payment_value_brl
FROM analytics.v_order_summary os
GROUP BY os.order_status, os.status_group
ORDER BY order_count DESC;

COMMENT ON VIEW analytics.v_executive_kpis IS
    'Global reconciled executive KPI summary (1 row). Use native dw.* / date views for dynamic Power BI slicing.';
COMMENT ON VIEW analytics.v_order_status_summary IS
    'Order count, missing-child exception counts, and BRL totals by all 8 order statuses (canceled & unavailable kept separate).';
