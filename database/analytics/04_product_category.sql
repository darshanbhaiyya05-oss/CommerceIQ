-- ============================================================================
-- CommerceIQ — database/analytics/04_product_category.sql
-- Purpose : Category Pareto performance & product-level sales analytics.
-- Note    : Filter = delivered orders. Distinct order counts across categories
--           are NON-ADDITIVE (one order can contain multiple categories).
-- ============================================================================

CREATE OR REPLACE VIEW analytics.v_category_performance AS
WITH cat_agg AS (
    SELECT
        p.category_english,
        p.translation_source,
        COUNT(*)::integer                               AS order_items,
        COUNT(DISTINCT i.order_id)::integer             AS distinct_delivered_orders,
        COUNT(DISTINCT i.product_id)::integer           AS distinct_products_sold,
        SUM(i.price)::NUMERIC(14, 2)                    AS delivered_gmv_brl,
        SUM(i.freight_value)::NUMERIC(14, 2)            AS delivered_freight_brl,
        ROUND(AVG(i.price)::NUMERIC, 2)                 AS avg_item_price_brl
    FROM dw.fact_order_items i
    JOIN dw.dim_products p
      ON p.product_id = i.product_id
    WHERE i.order_status = 'delivered'
    GROUP BY p.category_english, p.translation_source
),
ranked AS (
    SELECT
        *,
        DENSE_RANK() OVER (ORDER BY delivered_gmv_brl DESC) AS gmv_rank,
        ROUND(100.0 * delivered_gmv_brl / NULLIF(SUM(delivered_gmv_brl) OVER (), 0), 3) AS gmv_share_pct,
        ROUND(
            100.0 * SUM(delivered_gmv_brl) OVER (
                ORDER BY delivered_gmv_brl DESC, category_english ASC
                ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
            ) / NULLIF(SUM(delivered_gmv_brl) OVER (), 0),
            3
        ) AS cumulative_gmv_share_pct
    FROM cat_agg
)
SELECT
    gmv_rank,
    category_english,
    translation_source,
    delivered_gmv_brl,
    delivered_freight_brl,
    ROUND(100.0 * delivered_freight_brl / NULLIF(delivered_gmv_brl, 0), 2) AS freight_to_gmv_pct,
    order_items,
    distinct_delivered_orders,                          -- non-additive across categories!
    distinct_products_sold,
    avg_item_price_brl,
    gmv_share_pct,
    cumulative_gmv_share_pct,
    CASE
        WHEN cumulative_gmv_share_pct <= 80.0 THEN 'A (Top 80%)'
        WHEN cumulative_gmv_share_pct <= 95.0 THEN 'B (80%-95%)'
        ELSE 'C (Tail 5%)'
    END AS pareto_tier
FROM ranked
ORDER BY gmv_rank, category_english;

CREATE OR REPLACE VIEW analytics.v_product_performance AS
WITH prod_agg AS (
    SELECT
        i.product_id,
        p.category_english,
        p.translation_source,
        COUNT(*)::integer                               AS order_items,
        COUNT(DISTINCT i.order_id)::integer             AS distinct_delivered_orders,
        SUM(i.price)::NUMERIC(14, 2)                    AS delivered_gmv_brl,
        SUM(i.freight_value)::NUMERIC(14, 2)            AS delivered_freight_brl,
        ROUND(AVG(i.price)::NUMERIC, 2)                 AS avg_item_price_brl
    FROM dw.fact_order_items i
    JOIN dw.dim_products p
      ON p.product_id = i.product_id
    WHERE i.order_status = 'delivered'
    GROUP BY i.product_id, p.category_english, p.translation_source
)
SELECT
    RANK() OVER (ORDER BY delivered_gmv_brl DESC) AS gmv_rank,
    product_id,                                         -- anonymized ID; no product names in Olist source
    category_english,
    translation_source,
    delivered_gmv_brl,
    delivered_freight_brl,
    order_items,
    distinct_delivered_orders,
    avg_item_price_brl,
    ROUND(100.0 * delivered_gmv_brl / NULLIF(SUM(delivered_gmv_brl) OVER (), 0), 4) AS gmv_share_pct
FROM prod_agg
ORDER BY gmv_rank, product_id;

COMMENT ON VIEW analytics.v_category_performance IS 'Delivered category GMV, Pareto cumulative share & tiers (Unknown preserved; distinct_delivered_orders non-additive).';
COMMENT ON VIEW analytics.v_product_performance IS 'Delivered product GMV ranking (anonymized product_id; not profitability).';
