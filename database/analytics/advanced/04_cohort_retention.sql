-- ============================================================================
-- CommerceIQ — database/analytics/advanced/04_cohort_retention.sql
-- Purpose : Monthly cohort retention across complete window (2017-02..2018-08).
-- Policy  : First observed cohort uses ALL prior delivered history (prevents
--           misclassifying 2016/2017-01 buyers as new!). Future/incomplete cells
--           beyond 2018-08 are EXCLUDED (never coded as 0% retention!).
-- ============================================================================

CREATE OR REPLACE VIEW analytics.v_customer_cohort_retention AS
WITH cust_cohort AS (
    SELECT
        customer_unique_id,
        DATE_TRUNC('month', first_delivered_purchase_date)::date AS cohort_month
    FROM analytics.v_customer_profile
),
cohort_sizes AS (
    SELECT
        cohort_month,
        COUNT(DISTINCT customer_unique_id)::integer AS cohort_size
    FROM cust_cohort
    WHERE cohort_month BETWEEN DATE '2017-02-01' AND DATE '2018-08-01'
    GROUP BY cohort_month
),
activity AS (
    SELECT DISTINCT
        cc.cohort_month,
        DATE_TRUNC('month', fo.purchase_date_key)::date AS activity_month,
        cc.customer_unique_id
    FROM cust_cohort cc
    JOIN dw.fact_orders fo
      ON fo.customer_unique_id = cc.customer_unique_id
     AND fo.order_status = 'delivered'
    WHERE cc.cohort_month BETWEEN DATE '2017-02-01' AND DATE '2018-08-01'
      AND DATE_TRUNC('month', fo.purchase_date_key)::date <= DATE '2018-08-01'
),
valid_pairs AS (
    SELECT
        cs.cohort_month,
        cs.cohort_size,
        (cs.cohort_month + (gs.offset_m * INTERVAL '1 month'))::date AS activity_month,
        gs.offset_m::integer                                         AS months_since_first_purchase
    FROM cohort_sizes cs
    CROSS JOIN generate_series(0, 18) AS gs(offset_m)
    WHERE (cs.cohort_month + (gs.offset_m * INTERVAL '1 month'))::date <= DATE '2018-08-01'
),
active_counts AS (
    SELECT
        cohort_month,
        activity_month,
        COUNT(DISTINCT customer_unique_id)::integer AS active_customers
    FROM activity
    GROUP BY cohort_month, activity_month
)
SELECT
    TO_CHAR(vp.cohort_month, 'YYYY-MM')                                                     AS cohort_year_month,
    vp.cohort_month,
    vp.cohort_size,
    TO_CHAR(vp.activity_month, 'YYYY-MM')                                                   AS activity_year_month,
    vp.activity_month,
    vp.months_since_first_purchase,
    COALESCE(ac.active_customers, 0)                                                        AS active_customers,
    CASE WHEN vp.months_since_first_purchase > 0 THEN COALESCE(ac.active_customers, 0) ELSE 0 END
                                                                                            AS returning_customers,
    ROUND(100.0 * COALESCE(ac.active_customers, 0) / NULLIF(vp.cohort_size, 0), 3)          AS retention_pct
FROM valid_pairs vp
LEFT JOIN active_counts ac
  ON ac.cohort_month = vp.cohort_month
 AND ac.activity_month = vp.activity_month
ORDER BY vp.cohort_month, vp.months_since_first_purchase;

COMMENT ON VIEW analytics.v_customer_cohort_retention IS
    'Diagnostic monthly cohort retention (complete cohorts 2017-02..2018-08; excludes right-censored future cells > 2018-08).';
