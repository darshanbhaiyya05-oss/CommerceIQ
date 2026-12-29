-- ============================================================================
-- CommerceIQ — database/analytics/06_payment_analytics.sql
-- Purpose : Native payment-grain analytics by payment_type.
-- Note    : One order can use multiple payment methods; distinct_orders across
--           payment types are NON-ADDITIVE (do not sum to get total orders).
-- ============================================================================

CREATE OR REPLACE VIEW analytics.v_payment_performance AS
SELECT
    p.payment_type,
    COUNT(*)::integer                                                                       AS payment_transactions,
    COUNT(DISTINCT p.order_id)::integer                                                     AS distinct_orders,        -- non-additive!
    COUNT(*) FILTER (WHERE p.order_status = 'delivered')::integer                           AS delivered_transactions,
    SUM(p.payment_value)::NUMERIC(14, 2)                                                    AS total_recorded_payment_brl,
    COALESCE(SUM(p.payment_value) FILTER (WHERE p.order_status = 'delivered'), 0)::NUMERIC(14, 2)
                                                                                            AS delivered_recorded_payment_brl,
    ROUND(
        100.0 * SUM(p.payment_value) / NULLIF(SUM(SUM(p.payment_value)) OVER (), 0),
        2
    )                                                                                       AS payment_value_share_pct,
    ROUND(AVG(p.payment_value)::NUMERIC, 2)                                                 AS avg_payment_value_brl,
    ROUND(AVG(p.payment_installments)::NUMERIC, 2)                                          AS avg_installments,
    COUNT(*) FILTER (WHERE p.is_zero_payment)::integer                                      AS zero_value_payment_rows,
    COUNT(*) FILTER (WHERE p.is_zero_installments)::integer                                 AS zero_installment_rows,
    COUNT(DISTINCT p.order_id) FILTER (WHERE p.is_split_payment_order)::integer             AS split_payment_orders
FROM dw.fact_payments p
GROUP BY p.payment_type
ORDER BY total_recorded_payment_brl DESC;

COMMENT ON VIEW analytics.v_payment_performance IS
    'Recorded payment metrics at native payment grain (NOT net cash settlement; distinct_orders non-additive across methods).';
