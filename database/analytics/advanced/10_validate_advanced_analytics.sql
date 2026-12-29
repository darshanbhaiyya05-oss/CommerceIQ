-- ============================================================================
-- CommerceIQ — database/analytics/advanced/10_validate_advanced_analytics.sql
-- Purpose : Read-only validation queries for Phase 7 advanced analytics views.
-- ============================================================================

-- 1. Customer profile grain & GMV reconciliation (expect 93,358 / 2,801 / R$13,221,498.11)
SELECT COUNT(*) AS customers, COUNT(*) FILTER (WHERE is_repeat_by_order_id) AS repeat_order_id,
       SUM(observed_gmv_brl)::NUMERIC(14,2) AS sum_gmv
FROM analytics.v_customer_profile;

-- 2. Segment exclusivity & completeness
SELECT SUM(customer_count) AS total_customers, SUM(segment_gmv_brl)::NUMERIC(14,2) AS total_gmv
FROM analytics.v_customer_segment_summary;

-- 3. Cohort Month-0 check (all must be 100.000%)
SELECT COUNT(*) AS month0_rows, COUNT(*) FILTER (WHERE retention_pct <> 100.000) AS bad_month0
FROM analytics.v_customer_cohort_retention
WHERE months_since_first_purchase = 0;

-- 4. No future/right-censored cohort cells beyond 2018-08
SELECT COUNT(*) AS future_cells
FROM analytics.v_customer_cohort_retention
WHERE activity_month > DATE '2018-08-01';

-- 5. Delivery satisfaction comparison
SELECT * FROM analytics.v_delivery_satisfaction_summary;
