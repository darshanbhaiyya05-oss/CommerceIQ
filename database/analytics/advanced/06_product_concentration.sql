-- ============================================================================
-- CommerceIQ — database/analytics/advanced/06_product_concentration.sql
-- Purpose : Category & product Pareto concentration summary (80% & 90% thresholds).
-- ============================================================================

CREATE OR REPLACE VIEW analytics.v_product_concentration_summary AS
WITH cat_cum AS (
    SELECT
        category_english,
        delivered_gmv_brl,
        cumulative_gmv_share_pct
    FROM analytics.v_category_performance
),
prod_cum AS (
    SELECT
        product_id,
        delivered_gmv_brl,
        ROUND(
            100.0 * SUM(delivered_gmv_brl) OVER (
                ORDER BY delivered_gmv_brl DESC, product_id ASC
                ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
            ) / NULLIF(SUM(delivered_gmv_brl) OVER (), 0),
            4
        ) AS cum_pct
    FROM analytics.v_product_performance
)
SELECT
    'category'                                                                              AS entity_level,
    COUNT(*)::integer                                                                       AS total_entities,
    (COUNT(*) FILTER (WHERE cumulative_gmv_share_pct < 80.0) + 1)::integer                  AS entities_for_80pct_gmv,
    ROUND(100.0 * (COUNT(*) FILTER (WHERE cumulative_gmv_share_pct < 80.0) + 1) / NULLIF(COUNT(*), 0), 2)
                                                                                            AS pct_entities_for_80pct,
    (COUNT(*) FILTER (WHERE cumulative_gmv_share_pct < 90.0) + 1)::integer                  AS entities_for_90pct_gmv,
    SUM(delivered_gmv_brl)::NUMERIC(14, 2)                                                  AS total_delivered_gmv_brl
FROM cat_cum
UNION ALL
SELECT
    'product'                                                                               AS entity_level,
    COUNT(*)::integer                                                                       AS total_entities,
    (COUNT(*) FILTER (WHERE cum_pct < 80.0) + 1)::integer                                   AS entities_for_80pct_gmv,
    ROUND(100.0 * (COUNT(*) FILTER (WHERE cum_pct < 80.0) + 1) / NULLIF(COUNT(*), 0), 2)    AS pct_entities_for_80pct,
    (COUNT(*) FILTER (WHERE cum_pct < 90.0) + 1)::integer                                   AS entities_for_90pct_gmv,
    SUM(delivered_gmv_brl)::NUMERIC(14, 2)                                                  AS total_delivered_gmv_brl
FROM prod_cum;

COMMENT ON VIEW analytics.v_product_concentration_summary IS
    'Counts categories and anonymized products needed to reach 80% and 90% of delivered merchandise GMV.';
