# Preliminary Data Dictionary — CommerceIQ (Raw Source Layer)

> **Status:** Preliminary, read-only inspection from Phase 1 (`pandas 3.1.2` / `numpy 2.5.4` dtype inference on untouched raw CSVs).  
> **Note:** Key roles marked *(Expected — verify in Phase 2)* must be validated for referential integrity (orphan checks, status edge cases, cross-table consistency) during Phase 2.

---

## 1. `olist_orders_dataset.csv`
- **Rows × Columns:** `99,441 × 8` | **Encoding:** UTF-8 (no BOM) | **Delimiter:** `,` | **Exact Duplicates:** `0`
- **Expected Grain:** 1 row per order

| Column | Inferred Raw Dtype | Nulls | Distinct (Non-Null) | Business Meaning | Key Role | CommerceIQ Usage |
|---|---|---:|---:|---|---|---|
| `order_id` | `str` | 0 | 99,441 | Unique order identifier | **Candidate PK** *(verified unique, 0 nulls)* | Core join key & order counts |
| `customer_id` | `str` | 0 | 99,441 | Order-level customer reference (not persistent across orders) | **Candidate FK** → `customers.customer_id` *(verify in Phase 2)* | Transactional link to customers only |
| `order_status` | `str` | 0 | 8 | Lifecycle status (e.g., `delivered`, `canceled`, etc.) | Attribute | Status filtering (`delivered` for GMV), completion & cancellation KPIs |
| `order_purchase_timestamp` | `str` *(parse to timestamp)* | 0 | 98,875 | Timestamp when order was placed (`2016-09-04` to `2018-10-17`) | Date/Time | Primary time axis, growth, cohorts, seasonality |
| `order_approved_at` | `str` *(parse to timestamp)* | 160 | 90,733 | Timestamp when payment was approved (`2016-09-15` to `2018-09-03`) | Date/Time | Approval lag calculation *(verify nulls vs. status in Phase 2)* |
| `order_delivered_carrier_date` | `str` *(parse to timestamp)* | 1,783 | 81,018 | Timestamp handed to carrier (`2016-10-08` to `2018-09-11`) | Date/Time | Seller dispatch SLA *(verify nulls vs. status in Phase 2)* |
| `order_delivered_customer_date` | `str` *(parse to timestamp)* | 2,965 | 95,664 | Actual delivery timestamp to customer (`2016-10-11` to `2018-10-17`) | Date/Time | Total delivery duration & on-time/late SLA |
| `order_estimated_delivery_date` | `str` *(parse to timestamp)* | 0 | 459 | Promised/estimated delivery date (`2016-09-30` to `2018-11-12`) | Date/Time | SLA benchmark vs. actual delivery |

---

## 2. `olist_customers_dataset.csv`
- **Rows × Columns:** `99,441 × 5` | **Encoding:** UTF-8 (no BOM) | **Delimiter:** `,` | **Exact Duplicates:** `0`
- **Expected Grain:** 1 row per order-specific `customer_id`

| Column | Inferred Raw Dtype | Nulls | Distinct (Non-Null) | Business Meaning | Key Role | CommerceIQ Usage |
|---|---|---:|---:|---|---|---|
| `customer_id` | `str` | 0 | 99,441 | Order-specific customer ID | **Candidate PK** *(verified unique, 0 nulls)* | Join bridge to `orders.customer_id` |
| `customer_unique_id` | `str` | 0 | 96,096 | Persistent customer identifier across orders | **Business Entity Key** *(non-unique per table)* | Repeat purchases, unique customers, RFM, cohorts |
| `customer_zip_code_prefix` | `int64` *(leading-zero risk; pad to 5-char string later)* | 0 | 14,994 | First 5 digits of customer Brazilian CEP | **Expected FK** → `geolocation` *(verify in Phase 2)* | Geography join & regional mapping |
| `customer_city` | `str` | 0 | 4,119 | Customer city name (Portuguese) | Attribute | City-level distribution *(check normalization in Phase 2)* |
| `customer_state` | `str` | 0 | 27 | Two-letter Brazilian state code | Attribute | State & macro-region analytics |

---

## 3. `olist_order_items_dataset.csv`
- **Rows × Columns:** `112,650 × 7` | **Encoding:** UTF-8 (no BOM) | **Delimiter:** `,` | **Exact Duplicates:** `0`
- **Expected Grain:** 1 row per (`order_id`, `order_item_id`)

| Column | Inferred Raw Dtype | Nulls | Distinct (Non-Null) | Business Meaning | Key Role | CommerceIQ Usage |
|---|---|---:|---:|---|---|---|
| `order_id` | `str` | 0 | 98,666 | Order identifier *(775 fewer distinct orders than `orders`)* | **Composite PK (part 1) / Expected FK** → `orders` | Join to order header & status |
| `order_item_id` | `int64` | 0 | 21 | Sequential item number within an order (1..N) | **Composite PK (part 2)** *(composite verified unique)* | Line-item count & multi-item detection |
| `product_id` | `str` | 0 | 32,951 | Product identifier | **Expected FK** → `products` | Product/category analytics & basket check |
| `seller_id` | `str` | 0 | 3,095 | Seller/merchant fulfilling this item | **Expected FK** → `sellers` | Seller performance & SLA analytics |
| `shipping_limit_date` | `str` *(parse to timestamp)* | 0 | 93,318 | Seller deadline to hand item to logistics partner (`2016-09-19` to `2020-04-09`) | Date/Time | Seller dispatch compliance *(verify 2020 outliers in Phase 2)* |
| `price` | `float64` | 0 | 5,968 | Item merchandise price in BRL (excluding freight) | Measure | **Primary GMV** (filtered to `delivered` orders), AOV, Pareto |
| `freight_value` | `float64` | 0 | 6,999 | Shipping fee charged for this item in BRL | Measure | Freight-inclusive order value & freight share % *(not carrier cost)* |

---

## 4. `olist_order_payments_dataset.csv`
- **Rows × Columns:** `103,886 × 5` | **Encoding:** UTF-8 (no BOM) | **Delimiter:** `,` | **Exact Duplicates:** `0`
- **Expected Grain:** 1 row per (`order_id`, `payment_sequential`)

| Column | Inferred Raw Dtype | Nulls | Distinct (Non-Null) | Business Meaning | Key Role | CommerceIQ Usage |
|---|---|---:|---:|---|---|---|
| `order_id` | `str` | 0 | 99,440 | Order identifier *(1 fewer distinct order than `orders`)* | **Composite PK (part 1) / Expected FK** → `orders` | Pre-aggregate to `order_id` before comparing with items |
| `payment_sequential` | `int64` | 0 | 29 | Sequence index for split/multi-method payments | **Composite PK (part 2)** *(composite verified unique)* | Split-payment frequency analysis |
| `payment_type` | `str` | 0 | 5 | Payment method (credit card, boleto, voucher, etc.) | Attribute | Payment distribution *(inspect 5th type e.g. `not_defined` in Phase 2)* |
| `payment_installments` | `int64` | 0 | 24 | Number of installments chosen | Measure/Attribute | Installment behavior analysis |
| `payment_value` | `float64` | 0 | 29,077 | Recorded transaction value in BRL | Measure | Separate payment metric *(not confirmed net cash settlement)* |

---

## 5. `olist_order_reviews_dataset.csv`
- **Rows × Columns:** `99,224 × 7` | **Encoding:** UTF-8 (no BOM) | **Delimiter:** `,` | **Exact Duplicates:** `0`
- **Expected Grain:** 1 row per (`review_id`, `order_id`)

| Column | Inferred Raw Dtype | Nulls | Distinct (Non-Null) | Business Meaning | Key Role | CommerceIQ Usage |
|---|---|---:|---:|---|---|---|
| `review_id` | `str` | 0 | 98,410 | Survey review ID (**NOT unique alone**) | **Composite PK (part 1)** | Composite uniqueness *(verify multi-order `review_id` cases in Phase 2)* |
| `order_id` | `str` | 0 | 98,673 | Order identifier (**NOT unique alone**; 768 fewer than `orders`) | **Composite PK (part 2) / Expected FK** → `orders` | Review coverage & order satisfaction pairing |
| `review_score` | `int64` | 0 | 5 | Customer rating from 1 to 5 | Measure | Satisfaction KPIs, delay correlation, seller/category quality |
| `review_comment_title` | `str` | 87,656 | 4,527 | Optional short review title (Portuguese) | Text *(Out of Core Scope)* | Presence flag only if needed; text NLP excluded |
| `review_comment_message` | `str` | 58,247 | 36,159 | Optional free-text comment (Portuguese, anonymized) | Text *(Out of Core Scope)* | Presence flag only if needed; text NLP excluded |
| `review_creation_date` | `str` *(parse to timestamp)* | 0 | 636 | Survey dispatch date (`2016-10-02` to `2018-08-31`) | Date/Time | Review timing & lag vs. delivery |
| `review_answer_timestamp` | `str` *(parse to timestamp)* | 0 | 98,248 | Customer submission timestamp (`2016-10-07` to `2018-10-29`) | Date/Time | Review response latency analysis |

---

## 6. `olist_products_dataset.csv`
- **Rows × Columns:** `32,951 × 9` | **Encoding:** UTF-8 (no BOM) | **Delimiter:** `,` | **Exact Duplicates:** `0`
- **Expected Grain:** 1 row per `product_id`

| Column | Inferred Raw Dtype | Nulls | Distinct (Non-Null) | Business Meaning | Key Role | CommerceIQ Usage |
|---|---|---:|---:|---|---|---|
| `product_id` | `str` | 0 | 32,951 | Unique product identifier (no brand/title provided) | **Candidate PK** *(verified unique, 0 nulls)* | Join to `order_items` |
| `product_category_name` | `str` | 610 | 73 | Raw Portuguese category name *(73 vs. 71 translations!)* | **Expected FK** → `translation` | Category grouping (requires LEFT JOIN + fallback) |
| `product_name_lenght` *(raw typo)* | `float64` | 610 | 66 | Character length of product title *(misspelled `lenght`)* | Attribute | Optional metadata; rename in staging/DW |
| `product_description_lenght` *(raw typo)* | `float64` | 610 | 2,960 | Character length of description *(misspelled `lenght`)* | Attribute | Optional metadata; rename in staging/DW |
| `product_photos_qty` | `float64` | 610 | 19 | Number of product listing photos | Attribute | Optional exploratory attribute |
| `product_weight_g` | `float64` | 2 | 2,204 | Package weight in grams | Attribute | Potential freight-vs-weight check |
| `product_length_cm` | `float64` | 2 | 99 | Package length (cm) | Attribute | Optional shipping/dimension check |
| `product_height_cm` | `float64` | 2 | 102 | Package height (cm) | Attribute | Optional shipping/dimension check |
| `product_width_cm` | `float64` | 2 | 95 | Package width (cm) | Attribute | Optional shipping/dimension check |

---

## 7. `olist_sellers_dataset.csv`
- **Rows × Columns:** `3,095 × 4` | **Encoding:** UTF-8 (no BOM) | **Delimiter:** `,` | **Exact Duplicates:** `0`
- **Expected Grain:** 1 row per `seller_id`

| Column | Inferred Raw Dtype | Nulls | Distinct (Non-Null) | Business Meaning | Key Role | CommerceIQ Usage |
|---|---|---:|---:|---|---|---|
| `seller_id` | `str` | 0 | 3,095 | Unique merchant identifier | **Candidate PK** *(verified unique, 0 nulls)* | Join to `order_items` |
| `seller_zip_code_prefix` | `int64` *(leading-zero risk)* | 0 | 2,246 | First 5 digits of seller Brazilian CEP | **Expected FK** → `geolocation` *(verify in Phase 2)* | Seller location & corridor analysis |
| `seller_city` | `str` | 0 | 611 | Seller city name (Portuguese) | Attribute | City distribution *(check normalization in Phase 2)* |
| `seller_state` | `str` | 0 | 23 | Two-letter Brazilian state code *(23 of 27 states present)* | Attribute | Regional seller density |

---

## 8. `olist_geolocation_dataset.csv`
- **Rows × Columns:** `1,000,163 × 5` | **Encoding:** UTF-8 (no BOM) | **Delimiter:** `,` | **Exact Duplicates:** `261,831`
- **Expected Grain:** Coordinate sample per zip-code prefix (**many rows per prefix — NOT unique!**)

| Column | Inferred Raw Dtype | Nulls | Distinct (Non-Null) | Business Meaning | Key Role | CommerceIQ Usage |
|---|---|---:|---:|---|---|---|
| `geolocation_zip_code_prefix` | `int64` *(leading-zero risk)* | 0 | 19,015 | First 5 digits of Brazilian CEP | **Non-unique Lookup Key** | Must aggregate to 1 row/prefix before warehouse join |
| `geolocation_lat` | `float64` | 0 | 717,372 | Latitude coordinate | Attribute | Map coordinates *(check Brazil bounds in Phase 2)* |
| `geolocation_lng` | `float64` | 0 | 717,615 | Longitude coordinate | Attribute | Map coordinates *(check Brazil bounds in Phase 2)* |
| `geolocation_city` | `str` | 0 | 8,011 | City string (expected accent/case variants) | Attribute | Canonical city standardization *(verify in Phase 2)* |
| `geolocation_state` | `str` | 0 | 27 | Two-letter Brazilian state code | Attribute | State & macro-region assignment |

---

## 9. `product_category_name_translation.csv`
- **Rows × Columns:** `71 × 2` | **Encoding:** **UTF-8 with BOM (`utf-8-sig`)** | **Delimiter:** `,` | **Exact Duplicates:** `0`
- **Expected Grain:** 1 row per Portuguese category name

| Column | Inferred Raw Dtype | Nulls | Distinct (Non-Null) | Business Meaning | Key Role | CommerceIQ Usage |
|---|---|---:|---:|---|---|---|
| `product_category_name` | `str` | 0 | 71 | Portuguese category key | **Candidate PK** *(verified unique, 0 nulls)* | Join key from `products` |
| `product_category_name_english` | `str` | 0 | 71 | English category label | Unique Attribute | Dashboard & reporting category labels |

---

## Conceptual Source-Data Relationship Diagram

> This shows **raw source-table connections** (not the finalized PostgreSQL dimensional schema).

```text
olist_customers_dataset (customer_id PK, customer_unique_id)
        │  [1 : 1 expected on customer_id; N : 1 persistent buyers on customer_unique_id]
        ▼
olist_orders_dataset (order_id PK)
        ├── [1 : N] ──► olist_order_items_dataset (order_id, order_item_id PK)
        │                     ├── [N : 1] ──► olist_products_dataset (product_id PK)
        │                     │                     └── [N : 1, LEFT JOIN] ──► product_category_name_translation
        │                     └── [N : 1] ──► olist_sellers_dataset (seller_id PK)
        ├── [1 : N] ──► olist_order_payments_dataset (order_id, payment_sequential PK)
        └── [1 : N / M : N quirk] ──► olist_order_reviews_dataset (review_id, order_id PK)

olist_customers_dataset (customer_zip_code_prefix) ── [N : M raw! Must aggregate] ──► olist_geolocation_dataset
olist_sellers_dataset   (seller_zip_code_prefix)   ── [N : M raw! Must aggregate] ──► olist_geolocation_dataset
```
