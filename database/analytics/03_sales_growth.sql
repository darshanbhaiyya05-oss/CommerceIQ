-- ============================================================================
-- CommerceIQ — database/analytics/03_sales_growth.sql
-- Purpose : Monthly & yearly sales analytics + MoM, exact 12-month YoY,
--           rolling 3-month GMV, cumulative GMV, and rankings.
-- Policy  : Complete reporting window = 2017-02 .. 2018-08 (19 months).
--           YoY comparable months = Feb-Aug (exact date-shifted -12m join!).
-- ============================================================================

CREATE OR REPLACE VIEW analytics.v_monthly_sales AS
WITH calendar_months AS (
    SELECT
        DATE_TRUNC('month', date_key)::date AS month_start,
        year_num,
        year_quarter,
        month_num,
        year_month,
        BOOL_AND(is_complete_reporting_month) AS is_complete_reporting_month,
        BOOL_AND(is_yoy_comparable_month)     AS is_yoy_comparable_month
    FROM dw.dim_date
    WHERE date_key BETWEEN DATE '2016-09-01' AND DATE '2018-10-31'
    GROUP BY DATE_TRUNC('month', date_key)::date, year_num, year_quarter, month_num, year_month
),
monthly_agg AS (
    SELECT
        purchase_year_month                                                                 AS year_month,
        COUNT(*)::integer                                                                   AS total_orders,
        COUNT(*) FILTER (WHERE is_delivered)::integer                                       AS delivered_orders,
        COUNT(*) FILTER (WHERE is_canceled)::integer                                        AS canceled_orders,
        COUNT(*) FILTER (WHERE is_unavailable)::integer                                     AS unavailable_orders,
        COUNT(DISTINCT customer_unique_id)::integer                                         AS unique_customers_all,
        COUNT(DISTINCT customer_unique_id) FILTER (WHERE is_delivered)::integer             AS unique_customers_delivered,
        COALESCE(SUM(merchandise_value) FILTER (WHERE is_delivered), 0)::NUMERIC(14, 2)     AS delivered_gmv_brl,
        COALESCE(SUM(freight_value) FILTER (WHERE is_delivered), 0)::NUMERIC(14, 2)         AS delivered_freight_brl,
        COALESCE(SUM(gross_order_value) FILTER (WHERE is_delivered), 0)::NUMERIC(14, 2)     AS delivered_gross_brl
    FROM analytics.v_order_summary
    GROUP BY purchase_year_month
)
SELECT
    cm.month_start,
    cm.year_num,
    cm.year_quarter,
    cm.month_num,
    cm.year_month,
    cm.is_complete_reporting_month,
    cm.is_yoy_comparable_month,
    (COALESCE(ma.total_orders, 0) = 0)                                                      AS is_missing_coverage_month,
    COALESCE(ma.total_orders, 0)                                                            AS total_orders,
    COALESCE(ma.delivered_orders, 0)                                                        AS delivered_orders,
    COALESCE(ma.canceled_orders, 0)                                                         AS canceled_orders,
    COALESCE(ma.unavailable_orders, 0)                                                      AS unavailable_orders,
    COALESCE(ma.unique_customers_all, 0)                                                    AS unique_customers_all,
    COALESCE(ma.unique_customers_delivered, 0)                                              AS unique_customers_delivered,
    COALESCE(ma.delivered_gmv_brl, 0)::NUMERIC(14, 2)                                       AS delivered_gmv_brl,
    COALESCE(ma.delivered_freight_brl, 0)::NUMERIC(14, 2)                                   AS delivered_freight_brl,
    COALESCE(ma.delivered_gross_brl, 0)::NUMERIC(14, 2)                                     AS delivered_gross_brl,
    ROUND(
        COALESCE(ma.delivered_gmv_brl, 0) / NULLIF(ma.delivered_orders, 0),
        2
    )                                                                                       AS delivered_aov_gmv_brl,
    ROUND(
        100.0 * COALESCE(ma.delivered_orders, 0) / NULLIF(ma.total_orders, 0),
        2
    )                                                                                       AS completion_rate_pct
FROM calendar_months cm
LEFT JOIN monthly_agg ma
  ON ma.year_month = cm.year_month
ORDER BY cm.month_start;

CREATE OR REPLACE VIEW analytics.v_yearly_sales AS
SELECT
    year_num,
    COUNT(*) FILTER (WHERE NOT is_missing_coverage_month)::integer                          AS active_months,
    COUNT(*) FILTER (WHERE is_complete_reporting_month)::integer                            AS complete_months,
    (COUNT(*) FILTER (WHERE is_complete_reporting_month) = 12)                              AS is_full_calendar_year,
    SUM(total_orders)::integer                                                              AS total_orders,
    SUM(delivered_orders)::integer                                                          AS delivered_orders,
    SUM(canceled_orders)::integer                                                           AS canceled_orders,
    SUM(unavailable_orders)::integer                                                        AS unavailable_orders,
    SUM(delivered_gmv_brl)::NUMERIC(14, 2)                                                  AS delivered_gmv_brl,
    SUM(delivered_freight_brl)::NUMERIC(14, 2)                                              AS delivered_freight_brl,
    SUM(delivered_gross_brl)::NUMERIC(14, 2)                                                AS delivered_gross_brl,
    ROUND(SUM(delivered_gmv_brl) / NULLIF(SUM(delivered_orders), 0), 2)                     AS delivered_aov_gmv_brl
FROM analytics.v_monthly_sales
GROUP BY year_num
ORDER BY year_num;

CREATE OR REPLACE VIEW analytics.v_monthly_growth AS
WITH complete_window AS (
    SELECT *
    FROM analytics.v_monthly_sales
    WHERE is_complete_reporting_month = TRUE
)
SELECT
    c.month_start,
    c.year_num,
    c.month_num,
    c.year_month,
    c.is_yoy_comparable_month,
    c.delivered_orders,
    c.unique_customers_delivered,
    c.delivered_gmv_brl,
    c.delivered_gross_brl,
    c.delivered_aov_gmv_brl,
    -- Month-over-Month (previous calendar month inside complete window)
    LAG(c.delivered_gmv_brl, 1) OVER (ORDER BY c.month_start)                               AS prev_month_gmv_brl,
    ROUND(
        100.0 * (c.delivered_gmv_brl - LAG(c.delivered_gmv_brl, 1) OVER (ORDER BY c.month_start))
        / NULLIF(LAG(c.delivered_gmv_brl, 1) OVER (ORDER BY c.month_start), 0),
        2
    )                                                                                       AS mom_gmv_growth_pct,
    ROUND(
        100.0 * (c.delivered_orders - LAG(c.delivered_orders, 1) OVER (ORDER BY c.month_start))
        / NULLIF(LAG(c.delivered_orders, 1) OVER (ORDER BY c.month_start), 0),
        2
    )                                                                                       AS mom_orders_growth_pct,
    -- Year-over-Year using exact 12-month date shift (never blind LAG(12)!)
    py.delivered_gmv_brl                                                                    AS prior_year_gmv_brl,
    CASE
        WHEN c.is_yoy_comparable_month AND py.is_complete_reporting_month THEN
            ROUND(100.0 * (c.delivered_gmv_brl - py.delivered_gmv_brl) / NULLIF(py.delivered_gmv_brl, 0), 2)
        ELSE NULL
    END                                                                                     AS yoy_gmv_growth_pct,
    CASE
        WHEN c.is_yoy_comparable_month AND py.is_complete_reporting_month THEN
            ROUND(100.0 * (c.delivered_orders - py.delivered_orders) / NULLIF(py.delivered_orders, 0), 2)
        ELSE NULL
    END                                                                                     AS yoy_orders_growth_pct,
    -- Rolling 3-month & Cumulative GMV
    ROUND(
        AVG(c.delivered_gmv_brl) OVER (ORDER BY c.month_start ROWS BETWEEN 2 PRECEDING AND CURRENT ROW),
        2
    )                                                                                       AS rolling_3m_avg_gmv_brl,
    SUM(c.delivered_gmv_brl) OVER (ORDER BY c.month_start ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)::NUMERIC(14, 2)
                                                                                            AS cumulative_gmv_brl,
    -- Ranking functions
    RANK() OVER (ORDER BY c.delivered_gmv_brl DESC)                                         AS gmv_rank,
    DENSE_RANK() OVER (ORDER BY c.delivered_gmv_brl DESC)                                   AS gmv_dense_rank,
    ROW_NUMBER() OVER (ORDER BY c.month_start)                                              AS complete_month_seq
FROM complete_window c
LEFT JOIN analytics.v_monthly_sales py
  ON py.month_start = (c.month_start - INTERVAL '12 months')::date
ORDER BY c.month_start;

COMMENT ON VIEW analytics.v_monthly_sales IS 'Continuous monthly sales 2016-09..2018-10; distinguishes missing 2016-11 coverage from zero-order periods.';
COMMENT ON VIEW analytics.v_yearly_sales IS 'Yearly totals flagging partial calendar years (2016, 2018).';
COMMENT ON VIEW analytics.v_monthly_growth IS 'MoM, exact -12m YoY, rolling 3M, cumulative GMV, and rankings strictly on complete months (2017-02..2018-08).';
