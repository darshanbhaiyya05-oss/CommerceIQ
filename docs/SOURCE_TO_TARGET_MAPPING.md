# Source-to-Target ETL Mapping Contract — CommerceIQ (Phase 5 Blueprint)

> Maps Phase 3 processed staging CSVs (`data/processed/staging/*.csv`) → PostgreSQL `staging.*` → `dw.*` in strict foreign-key dependency order.

## 1. Required Load Order (Dependency-Safe)

| Step | Target Table | Source | Expected Rows | Load Rule / Dependencies |
|---:|---|---|---:|---|
| 1 | `staging.*` (10 tables) | `data/processed/staging/*.csv` | Exact manifest counts | `COPY` / bulk load; pass `format='ISO8601'` for `reviews_clean.csv` `review_creation_date` (mixed 10/19-char ISO strings!) |
| 2 | `dw.dim_date` | Generated SQL series | `852` | Continuous dates `2016-09-01` .. `2018-12-31`; flags `is_complete_reporting_month` (`2017-02..2018-08`) & `is_yoy_comparable_month` (`Feb..Aug`) |
| 3 | `dw.dim_order_status` | Static governed lookup | `8` | Seed the 8 verified Olist statuses (`delivered` = `is_gmv_eligible`) |
| 4 | `dw.dim_geography` | `staging.geography_lookup` | `19,177` | Direct 1:1 load; PK `zip_code_prefix` |
| 5 | `dw.dim_products` | `staging.products` | `32,951` | Direct 1:1 load; renames `product_category_name_english` → `category_english` |
| 6 | `dw.dim_sellers` | `staging.sellers` | `3,095` | Direct 1:1 load; FK → `dim_geography` |
| 7 | `dw.dim_customers` | `staging.customers` + `staging.orders` | `96,096` | Group by `customer_unique_id`; `MIN`/`MAX(order_purchase_timestamp)::DATE`; latest zip/city/state/region via `ROW_NUMBER() OVER (PARTITION BY customer_unique_id ORDER BY order_purchase_timestamp DESC, order_id DESC)` |
| 8 | `dw.fact_orders` | `staging.orders` + `staging.customers` | `99,441` | `JOIN staging.customers USING (customer_id)` to attach `customer_unique_id` + historical order-time `order_zip_code_prefix`, `order_city`, `order_state`, `order_macro_region`; cast timestamps to `::DATE` for date FKs |
| 9 | `dw.fact_order_items` | `staging.order_items` + `dw.fact_orders` | `112,650` | `JOIN dw.fact_orders USING (order_id)` to inherit `customer_unique_id`, `order_status`, `order_zip_code_prefix`, `purchase_date_key`; keep `shipping_limit_date` as `TIMESTAMP` (no FK to `dim_date`) |
| 10 | `dw.fact_payments` | `staging.payments` + `dw.fact_orders` | `103,886` | `JOIN dw.fact_orders USING (order_id)` to inherit conformed order keys; **do NOT join products/sellers** |
| 11 | `dw.fact_reviews` | `staging.reviews` + `dw.fact_orders` | `99,224` | `JOIN dw.fact_orders USING (order_id)` to inherit conformed order keys; cast creation/answer timestamps to `::DATE` FKs; **exclude `review_comment_title`/`message`** |

## 2. Key Column Transformations Summary

| Target Table | Target Column | Source Field / Expression | Note |
|---|---|---|---|
| `dw.dim_customers` | `latest_zip_code_prefix` | `staging.customers.customer_zip_code_prefix` (latest order) | Tie-break: `order_id DESC` |
| `dw.dim_customers` | `total_orders_all` | `staging.customers.customer_total_orders_all` | Verified `>= 1` |
| `dw.dim_products` | `category_english` | `staging.products.product_category_name_english` | Renamed for BI clarity |
| `dw.fact_orders` | `order_zip_code_prefix` | `staging.customers.customer_zip_code_prefix` | Historical order-time snapshot |
| `dw.fact_orders` | `order_city` / `order_state` / `order_macro_region` | `staging.customers.customer_*` | Preserved source attributes (never overridden by `dim_geography`) |
| `dw.fact_orders` | `*_date_key` | `order_*_timestamp::DATE` (nullable for approved/carrier/delivered) | Role-playing FKs to `dw.dim_date` |
| `dw.fact_order_items` | `price`, `freight_value` | Exact `NUMERIC(12, 2)` from `staging.order_items` | Zero float drift |
| `dw.fact_payments` | `payment_value` | Exact `NUMERIC(12, 2)` from `staging.payments` | Separate from GMV |
| `dw.fact_reviews` | `review_creation_date_key` / `review_answer_date_key` | `review_creation_date::DATE` / `review_answer_timestamp::DATE` | `review_creation_date` accepts both `YYYY-MM-DD` & `YYYY-MM-DD HH:MM:SS` |

## 3. Post-Load Reconciliation Targets (Phase 5 Acceptance Criteria)

- Row counts match every expected value above exactly.
- `SUM(price)` (`dw.fact_order_items`, `order_status='delivered'`): **`R$13,221,498.11`**
- `SUM(freight_value)` (`dw.fact_order_items`, `order_status='delivered'`): **`R$2,198,275.64`**
- `SUM(payment_value)` (`dw.fact_payments`, all orders): **`R$16,008,872.12`**
- `COUNT(*)` = `COUNT(DISTINCT PK)` on every dimension and fact table.
- Zero orphan foreign keys across all `dw` constraints.
