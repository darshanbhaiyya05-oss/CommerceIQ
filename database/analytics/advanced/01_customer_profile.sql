-- ============================================================================
-- CommerceIQ — database/analytics/advanced/01_customer_profile.sql
-- Purpose : Persistent customer behavior profile (1 row / delivered customer_unique_id).
-- Expected: 93,358 rows, 2,801 repeat buyers (order-ID def), ~3.00% repeat rate.
-- Reference date: 2018-10-18 (fixed historical snapshot, NEVER CURRENT_DATE).
-- ============================================================================

CREATE OR REPLACE VIEW analytics.v_customer_profile AS
WITH delivered_orders AS (
    SELECT
        os.customer_unique_id,
        os.order_id,
        os.purchase_date_key,
        os.merchandise_value,
        os.freight_value,
        os.order_state,
        os.order_macro_region,
        os.is_eligible_for_delivery_kpi,
        os.is_late_delivery,
        os.order_avg_review_score
    FROM analytics.v_order_summary os
    WHERE os.is_delivered = TRUE
),
cust_agg AS (
    SELECT
        d.customer_unique_id,
        MIN(d.purchase_date_key)                                            AS first_delivered_purchase_date,
        MAX(d.purchase_date_key)                                            AS latest_delivered_purchase_date,
        COUNT(DISTINCT d.order_id)::integer                                 AS delivered_orders,
        COUNT(DISTINCT d.purchase_date_key)::integer                        AS distinct_purchase_days,
        COALESCE(SUM(d.merchandise_value), 0)::NUMERIC(14, 2)               AS observed_gmv_brl,
        COALESCE(SUM(d.freight_value), 0)::NUMERIC(14, 2)                   AS observed_freight_brl,
        ROUND(
            COALESCE(SUM(d.merchandise_value), 0) / NULLIF(COUNT(DISTINCT d.order_id), 0),
            2
        )                                                                   AS customer_aov_gmv_brl,
        COUNT(*) FILTER (WHERE d.is_eligible_for_delivery_kpi)::integer     AS sla_eligible_orders,
        COUNT(*) FILTER (WHERE d.is_late_delivery = TRUE)::integer          AS late_orders,
        ROUND(AVG(d.order_avg_review_score)::NUMERIC, 3)                    AS avg_order_review_score
    FROM delivered_orders d
    GROUP BY d.customer_unique_id
)
SELECT
    c.customer_unique_id,
    c.first_delivered_purchase_date,
    c.latest_delivered_purchase_date,
    c.delivered_orders,
    c.distinct_purchase_days,
    (c.delivered_orders >= 2)                                               AS is_repeat_by_order_id,
    (c.distinct_purchase_days >= 2)                                         AS is_repeat_by_purchase_day,
    (c.delivered_orders >= 2 AND c.distinct_purchase_days = 1)              AS is_same_day_only_repeat,
    c.observed_gmv_brl,                                                     -- observed window ONLY (not true future CLV)
    c.observed_freight_brl,
    c.customer_aov_gmv_brl,
    (c.latest_delivered_purchase_date - c.first_delivered_purchase_date)::integer
                                                                            AS tenure_span_days,
    (DATE '2018-10-18' - c.latest_delivered_purchase_date)::integer         AS recency_days,
    dc.latest_state,
    dc.latest_macro_region,
    dc.has_multiple_zips,
    dc.has_multiple_cities,
    dc.has_multiple_states,
    c.sla_eligible_orders,
    c.late_orders,
    c.avg_order_review_score
FROM cust_agg c
JOIN dw.dim_customers dc
  ON dc.customer_unique_id = c.customer_unique_id;

COMMENT ON VIEW analytics.v_customer_profile IS
    'Delivered-customer behavioral profile (93,358 rows, customer_unique_id grain). Recency fixed to 2018-10-18 snapshot.';
