# Database Architecture — CommerceIQ (Phase 4)

## 1. Selected Model: Multi-Fact Constellation Schema (Galaxy Schema)

Four architectural alternatives were evaluated for the ~100k-order Olist marketplace dataset:

| Architecture | Evaluation | Decision |
|---|---|---|
| **Normalized 3NF OLTP Schema** | Minimizes redundancy but forces deep multi-table joins for every BI visual and increases Power BI ambiguity. | Rejected (poor BI ergonomics) |
| **Single-Fact Star Schema** | Cannot natively represent 4 incompatible business grains (`order_id`, `(order_id, order_item_id)`, `(order_id, payment_sequential)`, `(review_id, order_id)`) without inflating rows or discarding detail. | Rejected (causes fan-out!) |
| **Snowflake Schema** | Splits categories (`products → translation`) and geography (`customers → geo`, `sellers → geo`), adding unnecessary join hops for ~33k products and ~3k sellers. | Partially avoided (`category_translation` denormalized into `dim_products`; `dim_geography` kept as single conformed lookup) |
| **Multi-Fact Constellation Schema** | Separates each business process into its own grain-pure fact table sharing **conformed dimensions** (`dim_date`, `dim_order_status`, `dim_geography`, `dim_customers`, `dim_products`, `dim_sellers`). | **Selected** |

### Why Constellation Schema Prevents the Phase 2 Fan-Out Bug
In Phase 2, joining `orders × order_items × payments × reviews` directly multiplied rows (`99,441` → `119,143`, **`+19.81%`**) and inflated:
- Merchandise price (`price`): **`+5.02%` (`+R$682,055.95`)**
- Freight value (`freight_value`): **`+5.25%` (`+R$118,122.11`)**
- Recorded payment value (`payment_value`): **`+28.55%` (`+R$4,570,791.89`)**

Separating `fact_orders`, `fact_order_items`, `fact_payments`, and `fact_reviews` **structurally prevents accidental cross-grain summation** in Power BI and makes native-grain SQL aggregations unambiguous. However, **a star/constellation schema alone does not forbid bad SQL** — analysts must still pre-aggregate child facts to `order_id` inside CTEs before joining two facts together.

## 2. Logical PostgreSQL Schemas (`commerceiq`)

| Schema | Role | Contents (Phase 4) |
|---|---|---|
| `staging` | Mirror of validated Phase 3 staging CSVs (`data/processed/staging/*.csv`) | 10 tables (`orders`, `customers`, `order_items`, `payments`, `reviews`, `products`, `sellers`, `category_translation`, `geolocation`, `geography_lookup`) |
| `dw` | Governed analytical data warehouse | 6 conformed dimensions + 4 grain-separated fact tables |
| `analytics` | Governed SQL views, KPI contracts & Power BI consumption layer | **Empty in Phase 4** (populated in Phase 6) |

## 3. Key Architectural Decisions

1. **Natural Business Keys (No Unnecessary Surrogate Keys):** Stable hex IDs (`order_id`, `customer_unique_id`, `product_id`, `seller_id`, `review_id`) and standardized 5-char CEPs (`zip_code_prefix`) serve directly as PKs—simpler ETL, idempotent reloads, and zero surrogate lookup overhead at ~100k order scale.
2. **Historical Order-Time Geography vs. Customer Entity:** Because `250` persistent customers changed zip prefixes across orders (`122` changed city, `39` changed state), `dw.dim_customers` stores **latest observed attributes** (clearly labeled `latest_*`, tie-broken deterministically by `order_purchase_timestamp DESC, order_id DESC`), while **historical order-time geography** (`order_zip_code_prefix`, `order_city`, `order_state`, `order_macro_region`) is preserved on `dw.fact_orders` and conformed onto child facts. No SCD Type 2 overhead needed for a 3.0% repeat-rate snapshot.
3. **Conformed `dw.dim_order_status` (8 rows):** Tiny shared dimension providing unified status grouping (`Completed`/`In-Progress`/`Failed`), `is_gmv_eligible` (`delivered` only), and sort order across all 4 fact tables.
4. **No `dim_products` or `dim_sellers` FK on `fact_payments` / `fact_reviews`:** Payments and reviews occur at the **order** level (and `review_id` can span multiple orders). Linking them to products or sellers without an explicit allocation rule would fabricate product-level revenue/ratings.
5. **Review Free-Text Excluded from `dw`:** `review_comment_title` and `review_comment_message` remain in `staging.reviews` only (text NLP is outside core scope), keeping `dw.fact_reviews` compact for Power BI.
6. **Anomalous `2020` Shipping-Limit Dates:** Kept as `TIMESTAMP` attributes on `dw.fact_order_items` (no FK to `dim_date`), keeping `dw.dim_date` strictly **`2016-09-01` to `2018-12-31` (`852` days)** without 400+ empty future rows.
7. **Exact Financial Precision & Three-State Booleans:** All BRL columns use `NUMERIC(12, 2)` (never `FLOAT`/`DOUBLE PRECISION`). SLA flags (`is_late_delivery`, `is_late_delivery_exact_ts`) remain nullable `BOOLEAN`, enforced by `CHECK (is_eligible_for_delivery_kpi OR (is_late_delivery IS NULL AND is_late_delivery_exact_ts IS NULL))`.

## 4. Fact-to-Dimension Relationship Matrix

| Fact Table | `dim_date` | `dim_order_status` | `dim_geography` | `dim_customers` | `dim_products` | `dim_sellers` |
|---|---|---|---|---|---|---|
| `fact_orders` (`order_id`) | Purchase (active) + Approved/Carrier/Delivered/Estimated (inactive) | `order_status` | `order_zip_code_prefix` (order-time) | `customer_unique_id` | — | — |
| `fact_order_items` (`order_id, order_item_id`) | `purchase_date_key` | `order_status` | `order_zip_code_prefix` (inherited) | `customer_unique_id` | `product_id` | `seller_id` |
| `fact_payments` (`order_id, payment_sequential`) | `purchase_date_key` | `order_status` | `order_zip_code_prefix` (inherited) | `customer_unique_id` | — *(forbidden)* | — *(forbidden)* |
| `fact_reviews` (`review_id, order_id`) | Purchase (active) + Creation/Answer (inactive) | `order_status` | `order_zip_code_prefix` (inherited) | `customer_unique_id` | — *(forbidden)* | — *(forbidden)* |

## 5. Power BI Semantic Model Guidance

- **Relationships:** All `dim_* → fact_*` relationships are **`1 : *` single-direction cross-filter** (no bidirectional filters, no M:N joins between facts).
- **Role-playing dates:** Only `purchase_date_key → dim_date.date_key` is **active** per fact; delivery/review/estimated date relationships are **inactive** and invoked via `USERELATIONSHIP()`.
- **Additive vs. non-additive measures:** `SUM(price)`, `SUM(freight_value)`, and `SUM(payment_value)` are additive within their own fact tables. Order counts require `DISTINCTCOUNT(order_id)`; `AOV` and `On-Time %` are ratios (never averaged pre-computed percentages).
- **Preventing cross-fact filtering confusion:** Never place `dim_products[category_english]` on the same matrix expecting exact `fact_payments` or `fact_reviews` values without explaining that those facts are order-grain.

## 6. Conceptual SQL Fan-Out Rules (Correct vs. Incorrect)

- **Incorrect (causes `+28.55%` payment / `+5.02%` GMV inflation):** Joining `fact_order_items`, `fact_payments`, and `fact_reviews` directly on `order_id` and running `SUM(price)` / `SUM(payment_value)`.
- **Correct Pattern:** Aggregate each child fact to `order_id` inside its own CTE (`items_by_order`, `payments_by_order`, `reviews_by_order`), then `LEFT JOIN` each 1-row-per-order CTE onto `fact_orders`.
