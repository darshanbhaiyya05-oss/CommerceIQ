-- ============================================================================
-- CommerceIQ — database/analytics/advanced/03_repeat_purchase.sql
-- Purpose : Repeat-purchase diagnostics comparing order-ID vs. distinct-day
--           repeat rates, same-day transitions, and inter-purchase intervals.
-- ============================================================================

CREATE OR REPLACE VIEW analytics.v_repeat_purchase_summary AS
WITH ordered_tx AS (
    SELECT
        os.customer_unique_id,
        os.order_id,
        os.order_purchase_timestamp,
        os.purchase_date_key,
        LAG(os.order_purchase_timestamp) OVER (
            PARTITION BY os.customer_unique_id
            ORDER BY os.order_purchase_timestamp, os.order_id
        ) AS prev_purchase_ts
    FROM (
        SELECT
            fo.customer_unique_id,
            fo.order_id,
            fo.order_purchase_timestamp,
            fo.purchase_date_key
        FROM dw.fact_orders fo
        WHERE fo.order_status = 'delivered'
    ) os
),
gaps AS (
    SELECT
        EXTRACT(EPOCH FROM (order_purchase_timestamp - prev_purchase_ts)) / 86400.0 AS gap_days
    FROM ordered_tx
    WHERE prev_purchase_ts IS NOT NULL
)
SELECT
    (SELECT COUNT(*)::integer FROM analytics.v_customer_profile)                            AS delivered_unique_customers,
    (SELECT COUNT(*)::integer FROM analytics.v_customer_profile WHERE delivered_orders = 1) AS single_order_customers,
    (SELECT COUNT(*)::integer FROM analytics.v_customer_profile WHERE is_repeat_by_order_id) AS repeat_customers_by_order_id,
    ROUND(
        100.0 * (SELECT COUNT(*) FROM analytics.v_customer_profile WHERE is_repeat_by_order_id)
        / NULLIF((SELECT COUNT(*) FROM analytics.v_customer_profile), 0),
        3
    )                                                                                       AS repeat_rate_by_order_id_pct,
    (SELECT COUNT(*)::integer FROM analytics.v_customer_profile WHERE is_repeat_by_purchase_day)
                                                                                            AS repeat_customers_by_distinct_day,
    ROUND(
        100.0 * (SELECT COUNT(*) FROM analytics.v_customer_profile WHERE is_repeat_by_purchase_day)
        / NULLIF((SELECT COUNT(*) FROM analytics.v_customer_profile), 0),
        3
    )                                                                                       AS repeat_rate_by_distinct_day_pct,
    (SELECT COUNT(*)::integer FROM analytics.v_customer_profile WHERE is_same_day_only_repeat)
                                                                                            AS same_day_only_repeat_customers,
    (SELECT COUNT(*)::integer FROM gaps)                                                    AS repeat_order_transitions,
    (SELECT COUNT(*)::integer FROM gaps WHERE gap_days < 1.0)                               AS same_day_transitions,
    (SELECT ROUND(100.0 * COUNT(*) FILTER (WHERE gap_days < 1.0) / NULLIF(COUNT(*), 0), 2) FROM gaps)
                                                                                            AS same_day_transition_pct,
    (SELECT ROUND((PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY gap_days))::NUMERIC, 2) FROM gaps)
                                                                                            AS median_gap_days,
    (SELECT ROUND(AVG(gap_days)::NUMERIC, 2) FROM gaps)                                     AS mean_gap_days,
    (SELECT ROUND(AVG(observed_gmv_brl)::NUMERIC, 2) FROM analytics.v_customer_profile WHERE delivered_orders = 1)
                                                                                            AS avg_spend_one_time_brl,
    (SELECT ROUND(AVG(observed_gmv_brl)::NUMERIC, 2) FROM analytics.v_customer_profile WHERE is_repeat_by_order_id)
                                                                                            AS avg_spend_repeat_brl;

COMMENT ON VIEW analytics.v_repeat_purchase_summary IS
    'Compares order-ID vs distinct-day repeat rates, same-day transitions, and inter-purchase timing (delivered orders).';
