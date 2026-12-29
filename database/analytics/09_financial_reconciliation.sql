-- ============================================================================
-- CommerceIQ — database/analytics/09_financial_reconciliation.sql
-- Purpose : Order-level reconciliation comparing Gross Order Value
--           (merchandise + freight) vs. Recorded Payment Value.
-- Policy  : Preserves genuine business exceptions; never forces adjustments.
-- ============================================================================

CREATE OR REPLACE VIEW analytics.v_payment_reconciliation AS
SELECT
    os.order_id,
    os.order_status,
    os.purchase_year_month,
    os.merchandise_value,
    os.freight_value,
    os.gross_order_value,
    os.recorded_payment_value,
    (NOT os.has_item_record)                                                                AS is_missing_items,
    (NOT os.has_payment_record)                                                             AS is_missing_payment,
    CASE
        WHEN os.has_item_record AND os.has_payment_record
            THEN (os.recorded_payment_value - os.gross_order_value)::NUMERIC(14, 2)
        ELSE NULL
    END                                                                                     AS diff_payment_minus_gross_brl,
    CASE
        WHEN os.has_item_record AND os.has_payment_record
            THEN ABS(os.recorded_payment_value - os.gross_order_value)::NUMERIC(14, 2)
        ELSE NULL
    END                                                                                     AS abs_discrepancy_brl,
    CASE
        WHEN NOT os.has_item_record AND NOT os.has_payment_record THEN 'Missing both items & payments'
        WHEN NOT os.has_item_record                               THEN 'Missing items only'
        WHEN NOT os.has_payment_record                            THEN 'Missing payments only'
        WHEN ABS(os.recorded_payment_value - os.gross_order_value) < 0.01 THEN 'Exact match (< R$0.01)'
        WHEN ABS(os.recorded_payment_value - os.gross_order_value) <= 0.05 THEN 'Rounding diff (R$0.01-0.05)'
        WHEN ABS(os.recorded_payment_value - os.gross_order_value) <= 1.00 THEN 'Minor diff (R$0.05-1.00)'
        WHEN ABS(os.recorded_payment_value - os.gross_order_value) <= 10.00 THEN 'Moderate diff (R$1.00-10.00)'
        ELSE 'Large diff (> R$10.00)'
    END                                                                                     AS reconciliation_status
FROM analytics.v_order_summary os;

COMMENT ON VIEW analytics.v_payment_reconciliation IS
    'Order-level reconciliation (1 row / order_id = 99,441) preserving all legitimate missing-child & payment delta exceptions.';
