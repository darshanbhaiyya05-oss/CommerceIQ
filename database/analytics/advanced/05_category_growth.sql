-- ============================================================================
-- CommerceIQ — database/analytics/advanced/05_category_growth.sql
-- Purpose : Equivalent-period category YoY growth (Feb-Aug 2017 vs Feb-Aug 2018)
--           with absolute BRL change, share shift, growth contribution, and
--           freight burden (no profitability/margin claims!).
-- ============================================================================

CREATE OR REPLACE VIEW analytics.v_category_growth AS
WITH cat_period AS (
    SELECT
        p.category_english,
        d.year_num,
        SUM(i.price)::NUMERIC(14, 2)            AS gmv_brl,
        SUM(i.freight_value)::NUMERIC(14, 2)    AS freight_brl,
        COUNT(DISTINCT i.order_id)::integer     AS distinct_orders,
        COUNT(*)::integer                       AS order_items
    FROM dw.fact_order_items i
    JOIN dw.dim_products p
      ON p.product_id = i.product_id
    JOIN dw.dim_date d
      ON d.date_key = i.purchase_date_key
    WHERE i.order_status = 'delivered'
      AND d.is_yoy_comparable_month = TRUE      -- Feb-Aug 2017 & Feb-Aug 2018 only
    GROUP BY p.category_english, d.year_num
),
pivoted AS (
    SELECT
        category_english,
        COALESCE(SUM(gmv_brl) FILTER (WHERE year_num = 2017), 0)::NUMERIC(14, 2)     AS gmv_2017_brl,
        COALESCE(SUM(gmv_brl) FILTER (WHERE year_num = 2018), 0)::NUMERIC(14, 2)     AS gmv_2018_brl,
        COALESCE(SUM(freight_brl) FILTER (WHERE year_num = 2018), 0)::NUMERIC(14, 2) AS freight_2018_brl,
        COALESCE(SUM(distinct_orders) FILTER (WHERE year_num = 2017), 0)::integer    AS orders_2017,
        COALESCE(SUM(distinct_orders) FILTER (WHERE year_num = 2018), 0)::integer    AS orders_2018,
        COALESCE(SUM(order_items) FILTER (WHERE year_num = 2018), 0)::integer        AS items_2018
    FROM cat_period
    GROUP BY category_english
),
totals AS (
    SELECT
        SUM(gmv_2017_brl)::NUMERIC(14, 2) AS tot_2017,
        SUM(gmv_2018_brl)::NUMERIC(14, 2) AS tot_2018
    FROM pivoted
)
SELECT
    pv.category_english,
    pv.gmv_2017_brl,
    pv.gmv_2018_brl,
    (pv.gmv_2018_brl - pv.gmv_2017_brl)::NUMERIC(14, 2)                                     AS gmv_yoy_delta_brl,
    CASE
        WHEN pv.gmv_2017_brl >= 1000.00 THEN
            ROUND(100.0 * (pv.gmv_2018_brl - pv.gmv_2017_brl) / NULLIF(pv.gmv_2017_brl, 0), 2)
        ELSE NULL                                                                           -- suppress tiny-base % distortion
    END                                                                                     AS gmv_yoy_growth_pct,
    (pv.gmv_2017_brl < 1000.00)                                                             AS is_tiny_2017_baseline,
    pv.orders_2017,
    pv.orders_2018,
    ROUND(100.0 * (pv.orders_2018 - pv.orders_2017) / NULLIF(pv.orders_2017, 0), 2)        AS orders_yoy_growth_pct,
    ROUND(100.0 * pv.gmv_2017_brl / NULLIF(t.tot_2017, 0), 3)                               AS share_2017_pct,
    ROUND(100.0 * pv.gmv_2018_brl / NULLIF(t.tot_2018, 0), 3)                               AS share_2018_pct,
    ROUND(
        100.0 * pv.gmv_2018_brl / NULLIF(t.tot_2018, 0)
        - 100.0 * pv.gmv_2017_brl / NULLIF(t.tot_2017, 0),
        3
    )                                                                                       AS share_shift_pp,
    ROUND(
        100.0 * (pv.gmv_2018_brl - pv.gmv_2017_brl) / NULLIF(t.tot_2018 - t.tot_2017, 0),
        2
    )                                                                                       AS contribution_to_total_growth_pct,
    ROUND(100.0 * pv.freight_2018_brl / NULLIF(pv.gmv_2018_brl, 0), 2)                      AS freight_burden_2018_pct
FROM pivoted pv
CROSS JOIN totals t
ORDER BY gmv_yoy_delta_brl DESC;

COMMENT ON VIEW analytics.v_category_growth IS
    'Comparable YoY category growth (Feb-Aug 2017 vs Feb-Aug 2018); tiny baselines (<R$1k) flagged with NULL growth %.';
