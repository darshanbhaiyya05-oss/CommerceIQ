-- ============================================================================
-- CommerceIQ — database/analytics/08_review_analytics.sql
-- Purpose : Review score distribution & summary contrasting review-record grain
--           vs. order-weighted average (no item-join multiplication).
-- ============================================================================

CREATE OR REPLACE VIEW analytics.v_review_performance AS
SELECT
    r.review_score,
    COUNT(*)::integer                                                                       AS review_records_all,
    ROUND(100.0 * COUNT(*) / NULLIF(SUM(COUNT(*)) OVER (), 0), 2)                           AS share_all_pct,
    COUNT(DISTINCT r.order_id)::integer                                                     AS distinct_orders_all,
    COUNT(*) FILTER (WHERE r.order_status = 'delivered')::integer                           AS review_records_delivered,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE r.order_status = 'delivered')
        / NULLIF(SUM(COUNT(*) FILTER (WHERE r.order_status = 'delivered')) OVER (), 0),
        2
    )                                                                                       AS share_delivered_pct
FROM dw.fact_reviews r
GROUP BY r.review_score
ORDER BY r.review_score;

CREATE OR REPLACE VIEW analytics.v_review_summary_metrics AS
WITH order_review_avg AS (
    SELECT
        r.order_id,
        r.order_status,
        AVG(r.review_score)::NUMERIC AS order_mean_score
    FROM dw.fact_reviews r
    GROUP BY r.order_id, r.order_status
),
order_totals AS (
    SELECT
        COUNT(*)::integer                                           AS total_orders,
        COUNT(*) FILTER (WHERE order_status = 'delivered')::integer AS delivered_orders
    FROM dw.fact_orders
)
SELECT
    (SELECT COUNT(*)::integer FROM dw.fact_reviews)                                         AS review_records_all,
    (SELECT COUNT(DISTINCT order_id)::integer FROM dw.fact_reviews)                         AS reviewed_orders_all,
    (SELECT total_orders FROM order_totals)                                                 AS total_orders,
    ROUND(
        100.0 * (SELECT COUNT(DISTINCT order_id) FROM dw.fact_reviews)
        / NULLIF((SELECT total_orders FROM order_totals), 0),
        2
    )                                                                                       AS review_coverage_all_pct,
    (SELECT COUNT(*)::integer FROM dw.fact_reviews WHERE order_status = 'delivered')        AS review_records_delivered,
    (SELECT COUNT(DISTINCT order_id)::integer FROM dw.fact_reviews WHERE order_status = 'delivered')
                                                                                            AS reviewed_orders_delivered,
    (SELECT delivered_orders FROM order_totals)                                             AS delivered_orders,
    ROUND(
        100.0 * (SELECT COUNT(DISTINCT order_id) FROM dw.fact_reviews WHERE order_status = 'delivered')
        / NULLIF((SELECT delivered_orders FROM order_totals), 0),
        2
    )                                                                                       AS review_coverage_delivered_pct,
    (SELECT ROUND(AVG(review_score)::NUMERIC, 3) FROM dw.fact_reviews)                      AS avg_score_record_grain_all,
    (SELECT ROUND(AVG(order_mean_score), 3) FROM order_review_avg)                          AS avg_score_order_weighted_all,
    (SELECT ROUND(AVG(review_score)::NUMERIC, 3) FROM dw.fact_reviews WHERE order_status = 'delivered')
                                                                                            AS avg_score_record_grain_delivered,
    (SELECT ROUND(AVG(order_mean_score), 3) FROM order_review_avg WHERE order_status = 'delivered')
                                                                                            AS avg_score_order_weighted_delivered;

COMMENT ON VIEW analytics.v_review_performance IS 'Review score 1-5 distribution at native review grain.';
COMMENT ON VIEW analytics.v_review_summary_metrics IS 'Contrasts review-record-grain average vs. equal-weight order-level average (All & Delivered).';
