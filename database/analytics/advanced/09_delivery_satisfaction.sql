-- ============================================================================
-- CommerceIQ — database/analytics/advanced/09_delivery_satisfaction.sql
-- Purpose : On-time vs. late review comparison (order-weighted AND record-grain)
--           supporting non-parametric statistical testing in Python.
-- Framing : Statistical ASSOCIATION only — never proven causation.
-- ============================================================================

CREATE OR REPLACE VIEW analytics.v_delivery_satisfaction_summary AS
WITH order_level AS (
    SELECT
        os.order_id,
        os.is_late_delivery,
        (os.delivered_date_key - os.estimated_date_key)::integer AS delay_calendar_days,
        os.order_avg_review_score,
        os.order_min_review_score
    FROM analytics.v_order_summary os
    WHERE os.is_eligible_for_delivery_kpi = TRUE
      AND os.is_reviewed_order = TRUE
),
record_level AS (
    SELECT
        r.review_score,
        fo.is_late_delivery
    FROM dw.fact_reviews r
    JOIN dw.fact_orders fo ON fo.order_id = r.order_id
    WHERE fo.is_eligible_for_delivery_kpi = TRUE
)
SELECT
    CASE WHEN ol.is_late_delivery THEN 'Late Delivery' ELSE 'On-Time / Early' END         AS delivery_group,
    COUNT(*)::integer                                                                       AS reviewed_orders_order_grain,
    ROUND(AVG(ol.order_avg_review_score)::NUMERIC, 3)                                       AS avg_review_score_order_weighted,
    ROUND(
        (PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY ol.order_avg_review_score))::NUMERIC,
        2
    )                                                                                       AS median_review_score_order_weighted,
    ROUND(100.0 * COUNT(*) FILTER (WHERE ol.order_avg_review_score = 1) / NULLIF(COUNT(*), 0), 2)
                                                                                            AS pure_1star_orders_pct,
    ROUND(100.0 * COUNT(*) FILTER (WHERE ol.order_avg_review_score = 5) / NULLIF(COUNT(*), 0), 2)
                                                                                            AS pure_5star_orders_pct,
    (SELECT COUNT(*)::integer FROM record_level rl WHERE rl.is_late_delivery = ol.is_late_delivery)
                                                                                            AS review_records_count,
    (SELECT ROUND(AVG(rl.review_score)::NUMERIC, 3) FROM record_level rl WHERE rl.is_late_delivery = ol.is_late_delivery)
                                                                                            AS avg_review_score_record_grain,
    (SELECT ROUND(100.0 * COUNT(*) FILTER (WHERE rl.review_score = 1) / NULLIF(COUNT(*), 0), 2)
     FROM record_level rl WHERE rl.is_late_delivery = ol.is_late_delivery)                  AS record_1star_pct
FROM order_level ol
GROUP BY ol.is_late_delivery
ORDER BY ol.is_late_delivery;

CREATE OR REPLACE VIEW analytics.v_delivery_review_pairs AS
SELECT
    os.order_id,
    os.customer_unique_id,
    os.is_late_delivery,
    (os.delivered_date_key - os.estimated_date_key)::integer AS delay_calendar_days,
    os.delivery_duration_days,
    os.order_avg_review_score,
    os.has_shared_review_id,
    os.is_multi_review_order
FROM analytics.v_order_summary os
WHERE os.is_eligible_for_delivery_kpi = TRUE
  AND os.is_reviewed_order = TRUE;

COMMENT ON VIEW analytics.v_delivery_satisfaction_summary IS
    'On-time vs late delivery rating comparison (calendar-date SLA; order-weighted & record-grain). Association != causation.';
COMMENT ON VIEW analytics.v_delivery_review_pairs IS
    'Eligible reviewed delivered orders for Python non-parametric statistical tests (Spearman, Mann-Whitney U, bootstrap CI).';
