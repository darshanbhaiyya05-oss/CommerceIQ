# Indexing Strategy — CommerceIQ (`database/04_create_indexes.sql`)

PostgreSQL automatically creates unique B-tree indexes for every `PRIMARY KEY` and `UNIQUE` constraint (e.g., `order_id`, `customer_id`, `(order_id, order_item_id)`, `(order_id, payment_sequential)`, `(review_id, order_id)`, `product_id`, `seller_id`, `zip_code_prefix`, `date_key`). Custom indexes below **do not duplicate** those constraints and target expected analytical query predicates.

| Index | Table | Column(s) | Analytical Purpose |
|---|---|---|---|
| `idx_stg_customers_unique_id` | `staging.customers` | `(customer_unique_id)` | Speeds Phase 5 `dim_customers` grouping/window build |
| `idx_stg_geo_zip` | `staging.geolocation` | `(geolocation_zip_code_prefix)` | Ad-hoc lineage checks on coordinate observations |
| `idx_fact_orders_customer_unique` | `dw.fact_orders` | `(customer_unique_id)` | Customer order history, cohorts & repeat-purchase SQL |
| `idx_fact_orders_purchase_date` | `dw.fact_orders` | `(purchase_date_key)` | Time-series filtering & MoM/YoY joins to `dim_date` |
| `idx_fact_orders_status` | `dw.fact_orders` | `(order_status)` | Completion/cancellation filtering |
| `idx_fact_orders_status_date` | `dw.fact_orders` | `(order_status, purchase_date_key)` | Dominant executive KPI predicate (`delivered` + date range) |
| `idx_fact_orders_geo_zip` | `dw.fact_orders` | `(order_zip_code_prefix)` | Joins to `dim_geography` for map/regional visuals |
| `idx_fact_orders_state` | `dw.fact_orders` | `(order_state)` | Fast state-level SLA & order aggregations |
| `idx_fact_orders_delivered_date` | `dw.fact_orders` | `(delivered_date_key) WHERE NOT NULL` | Partial index for delivery-date SLA reports (omits 2,965 nulls) |
| `idx_fact_items_product` | `dw.fact_order_items` | `(product_id)` | Product & category GMV / Pareto joins |
| `idx_fact_items_seller` | `dw.fact_order_items` | `(seller_id)` | Seller scorecard aggregations |
| `idx_fact_items_customer_unique` | `dw.fact_order_items` | `(customer_unique_id)` | Customer observed-period spend (GMV) queries |
| `idx_fact_items_purchase_date` | `dw.fact_order_items` | `(purchase_date_key)` | Monthly GMV trends |
| `idx_fact_items_status_date` | `dw.fact_order_items` | `(order_status, purchase_date_key)` | Primary GMV query path (`delivered` + date range) |
| `idx_fact_items_geo_zip` | `dw.fact_order_items` | `(order_zip_code_prefix)` | Historical customer-region GMV slicing |
| `idx_fact_payments_purchase_date` | `dw.fact_payments` | `(purchase_date_key)` | Payment trend analysis |
| `idx_fact_payments_customer_unique` | `dw.fact_payments` | `(customer_unique_id)` | Customer payment-mix queries |
| `idx_fact_payments_type` | `dw.fact_payments` | `(payment_type)` | Payment method share aggregations |
| `idx_fact_payments_status` | `dw.fact_payments` | `(order_status)` | Status-filtered payment reconciliation |
| `idx_fact_reviews_order_id` | `dw.fact_reviews` | `(order_id)` | Order-level review lookups (PK leads with `review_id`) |
| `idx_fact_reviews_creation_date` | `dw.fact_reviews` | `(review_creation_date_key)` | Review timing trends |
| `idx_fact_reviews_purchase_date` | `dw.fact_reviews` | `(purchase_date_key)` | Cohort/purchase-date aligned review scoring |
| `idx_fact_reviews_score` | `dw.fact_reviews` | `(review_score)` | Rating distribution filtering |
| `idx_dim_products_category_en` | `dw.dim_products` | `(category_english)` | Category-level slicers |
| `idx_dim_sellers_state` | `dw.dim_sellers` | `(seller_state)` | Regional seller density filtering |
| `idx_dim_geo_state_region` | `dw.dim_geography` | `(representative_state, macro_region)` | Hierarchical regional drill-down |
| `idx_dim_date_year_month` | `dw.dim_date` | `(year_month)` | Monthly rollups & period joins |

*Note: At ~100k order scale, PostgreSQL's planner may choose sequential scans for wide full-table aggregations; actual index effectiveness will be benchmarked with `EXPLAIN ANALYZE` in Phase 6 after loading data.*
