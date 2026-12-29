-- ============================================================================
-- CommerceIQ — database/analytics/advanced/02_customer_segmentation.sql
-- Purpose : Modified, mutually exclusive, deterministic RFM-inspired segments.
-- Policy  : Thresholds: Repeat (>=2 delivered orders), Recent (recency <= 180d),
--           High-Spend (observed_gmv_brl >= 250.00). No "confirmed churn" labels!
-- ============================================================================

CREATE OR REPLACE VIEW analytics.v_customer_segments AS
SELECT
    cp.customer_unique_id,
    cp.delivered_orders,
    cp.distinct_purchase_days,
    cp.is_repeat_by_order_id,
    cp.is_repeat_by_purchase_day,
    cp.recency_days,
    cp.observed_gmv_brl,
    cp.customer_aov_gmv_brl,
    cp.latest_state,
    cp.latest_macro_region,
    CASE WHEN cp.recency_days <= 180 THEN 'Recent (<=180d)' ELSE 'Older (>180d)' END          AS recency_tier,
    CASE WHEN cp.delivered_orders >= 2 THEN 'Repeat (>=2 orders)' ELSE 'One-Time (1 order)' END AS frequency_tier,
    CASE WHEN cp.observed_gmv_brl >= 250.00 THEN 'High-Spend (>=R$250)' ELSE 'Regular (<R$250)' END AS monetary_tier,
    CASE
        WHEN cp.delivered_orders >= 2 AND cp.observed_gmv_brl >= 250.00 THEN 'Repeat High-Spend'
        WHEN cp.delivered_orders >= 2                                    THEN 'Other Repeat Buyers'
        WHEN cp.recency_days <= 180 AND cp.observed_gmv_brl >= 250.00    THEN 'Recent High-Spend One-Time'
        WHEN cp.recency_days <= 180                                      THEN 'Recent Regular One-Time'
        WHEN cp.observed_gmv_brl >= 250.00                               THEN 'Older High-Spend One-Time'
        ELSE 'Older Regular One-Time'
    END                                                                                      AS customer_segment,
    CASE
        WHEN cp.delivered_orders >= 2 AND cp.observed_gmv_brl >= 250.00 THEN 1
        WHEN cp.delivered_orders >= 2                                    THEN 2
        WHEN cp.recency_days <= 180 AND cp.observed_gmv_brl >= 250.00    THEN 3
        WHEN cp.recency_days <= 180                                      THEN 4
        WHEN cp.observed_gmv_brl >= 250.00                               THEN 5
        ELSE 6
    END                                                                                      AS segment_sort_order
FROM analytics.v_customer_profile cp;

CREATE OR REPLACE VIEW analytics.v_customer_segment_summary AS
SELECT
    segment_sort_order,
    customer_segment,
    COUNT(*)::integer                                                                       AS customer_count,
    ROUND(100.0 * COUNT(*) / NULLIF(SUM(COUNT(*)) OVER (), 0), 2)                           AS customer_share_pct,
    SUM(observed_gmv_brl)::NUMERIC(14, 2)                                                   AS segment_gmv_brl,
    ROUND(100.0 * SUM(observed_gmv_brl) / NULLIF(SUM(SUM(observed_gmv_brl)) OVER (), 0), 2) AS gmv_share_pct,
    ROUND(AVG(observed_gmv_brl)::NUMERIC, 2)                                                AS avg_observed_spend_brl,
    ROUND(
        (PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY observed_gmv_brl))::NUMERIC,
        2
    )                                                                                       AS median_observed_spend_brl,
    ROUND(AVG(delivered_orders)::NUMERIC, 3)                                                AS avg_delivered_orders,
    ROUND(AVG(recency_days)::NUMERIC, 1)                                                    AS avg_recency_days,
    ROUND(
        (PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY recency_days))::NUMERIC,
        1
    )                                                                                       AS median_recency_days
FROM analytics.v_customer_segments
GROUP BY segment_sort_order, customer_segment
ORDER BY segment_sort_order;

COMMENT ON VIEW analytics.v_customer_segments IS 'Mutually exclusive RFM-inspired segmentation (no churn labels; snapshot ref 2018-10-18).';
COMMENT ON VIEW analytics.v_customer_segment_summary IS 'Segment counts, GMV contribution, avg/median spend, frequency & recency.';
