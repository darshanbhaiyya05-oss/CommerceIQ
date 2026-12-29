-- ============================================================================
-- CommerceIQ — database/analytics/10_validate_analytics.sql
-- Purpose : Read-only verification queries comparing analytics.* views against
--           validated Phase 5 warehouse benchmarks.
-- ============================================================================

-- 1. Order summary grain check (must be 99,441 rows & 99,441 distinct order_ids)
SELECT COUNT(*) AS row_count, COUNT(DISTINCT order_id) AS distinct_orders
FROM analytics.v_order_summary;

-- 2. Executive KPI headline output
SELECT * FROM analytics.v_executive_kpis;

-- 3. Monthly sales completeness & missing 2016-11 check
SELECT year_month, total_orders, delivered_orders, delivered_gmv_brl,
       is_complete_reporting_month, is_yoy_comparable_month, is_missing_coverage_month
FROM analytics.v_monthly_sales
ORDER BY month_start;

-- 4. Growth & YoY check (complete window only)
SELECT year_month, delivered_gmv_brl, mom_gmv_growth_pct, yoy_gmv_growth_pct,
       rolling_3m_avg_gmv_brl, cumulative_gmv_brl, gmv_rank
FROM analytics.v_monthly_growth
ORDER BY month_start;

-- 5. Reconciliation bucket distribution
SELECT reconciliation_status, COUNT(*) AS order_count
FROM analytics.v_payment_reconciliation
GROUP BY reconciliation_status
ORDER BY order_count DESC;
