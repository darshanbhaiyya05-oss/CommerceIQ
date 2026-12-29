-- ============================================================================
-- CommerceIQ — database/analytics/advanced/07_regional_diagnostics.sql
-- Purpose : Regional cancellation/unavailable rates, freight burden, seller
--           presence vs. demand, and Feb-Aug YoY growth (no population claims!).
-- ============================================================================

CREATE OR REPLACE VIEW analytics.v_regional_diagnostics AS
WITH yoy_reg AS (
    SELECT
        os.order_macro_region AS macro_region,
        COALESCE(SUM(os.merchandise_value) FILTER (WHERE os.is_delivered AND os.purchase_year = 2017), 0)::NUMERIC(14, 2) AS gmv_2017_yoy_brl,
        COALESCE(SUM(os.merchandise_value) FILTER (WHERE os.is_delivered AND os.purchase_year = 2018), 0)::NUMERIC(14, 2) AS gmv_2018_yoy_brl
    FROM analytics.v_order_summary os
    WHERE os.is_yoy_comparable_month = TRUE
    GROUP BY os.order_macro_region
),
base_reg AS (
    SELECT
        os.order_macro_region AS macro_region,
        COUNT(*)::integer                                                                   AS total_orders,
        COUNT(*) FILTER (WHERE os.is_delivered)::integer                                    AS delivered_orders,
        ROUND(100.0 * COUNT(*) FILTER (WHERE os.is_canceled) / NULLIF(COUNT(*), 0), 2)      AS cancellation_rate_pct,
        ROUND(100.0 * COUNT(*) FILTER (WHERE os.is_unavailable) / NULLIF(COUNT(*), 0), 2)   AS unavailable_rate_pct,
        COALESCE(SUM(os.merchandise_value) FILTER (WHERE os.is_delivered), 0)::NUMERIC(14, 2) AS delivered_gmv_brl,
        COALESCE(SUM(os.freight_value) FILTER (WHERE os.is_delivered), 0)::NUMERIC(14, 2)   AS delivered_freight_brl,
        ROUND(
            100.0 * COALESCE(SUM(os.freight_value) FILTER (WHERE os.is_delivered), 0)
            / NULLIF(COALESCE(SUM(os.merchandise_value) FILTER (WHERE os.is_delivered), 0), 0),
            2
        )                                                                                   AS freight_to_gmv_pct,
        ROUND(
            100.0 * COUNT(*) FILTER (WHERE os.is_late_delivery = TRUE)
            / NULLIF(COUNT(*) FILTER (WHERE os.is_eligible_for_delivery_kpi), 0),
            2
        )                                                                                   AS late_delivery_rate_pct,
        ROUND(
            AVG(os.delivery_duration_days) FILTER (WHERE os.is_eligible_for_delivery_kpi)::NUMERIC,
            2
        )                                                                                   AS avg_delivery_days
    FROM analytics.v_order_summary os
    GROUP BY os.order_macro_region
),
sellers_reg AS (
    SELECT seller_macro_region AS macro_region, COUNT(*)::integer AS seller_count
    FROM dw.dim_sellers
    GROUP BY seller_macro_region
)
SELECT
    b.macro_region,
    b.total_orders,
    b.delivered_orders,
    b.delivered_gmv_brl,
    b.delivered_freight_brl,
    b.freight_to_gmv_pct,
    b.cancellation_rate_pct,
    b.unavailable_rate_pct,
    b.late_delivery_rate_pct,
    b.avg_delivery_days,
    COALESCE(s.seller_count, 0)                                                             AS seller_count,
    ROUND(b.delivered_orders::NUMERIC / NULLIF(COALESCE(s.seller_count, 0), 0), 1)          AS delivered_orders_per_local_seller,
    y.gmv_2017_yoy_brl,
    y.gmv_2018_yoy_brl,
    ROUND(100.0 * (y.gmv_2018_yoy_brl - y.gmv_2017_yoy_brl) / NULLIF(y.gmv_2017_yoy_brl, 0), 2)
                                                                                            AS gmv_yoy_growth_pct
FROM base_reg b
LEFT JOIN yoy_reg y ON y.macro_region = b.macro_region
LEFT JOIN sellers_reg s ON s.macro_region = b.macro_region
ORDER BY b.delivered_gmv_brl DESC;

COMMENT ON VIEW analytics.v_regional_diagnostics IS
    'Historical order-time regional diagnostics incl. Feb-Aug YoY growth, failure rates & local seller counts (no population claims).';
