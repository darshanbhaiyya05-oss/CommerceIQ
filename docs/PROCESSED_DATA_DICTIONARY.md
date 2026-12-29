# Processed Staging Data Dictionary — CommerceIQ (Phase 3)

All 10 validated staging datasets reside under `data/processed/staging/` (UTF-8, LF line endings, gitignored).  
See [`docs/PROCESSED_DATA_MANIFEST.csv`](PROCESSED_DATA_MANIFEST.csv) for exact byte sizes and SHA-256 checksums.

## CSV Reload Guidance (Preserving Exact Types & Precision)

Because staging files are stored as portable UTF-8 CSVs, downstream loaders (Phase 4/5 ETL or notebooks) **must** read them via `src.preprocessing.validators.load_staging_from_disk()` or explicitly specify:
- **String / Zip columns:** Load `*_id` and `*_zip_code_prefix` / `zip_code_prefix` as `string` so leading zeros (`01037`) are never stripped.
- **Timestamps:** Parse `order_*`, `shipping_limit_date`, and `review_*` columns as datetime.
- **Monetary values:** Load or convert `price`, `freight_value`, and `payment_value` with `Decimal` (2-decimal centavo precision) for reconciliation checks.
- **Nullable booleans:** Empty CSV cells in `is_late_delivery` and `is_late_delivery_exact_ts` represent **`NA` / unknown** (ineligible orders), **not** `False`.

---

## Dataset Summary & Grains

| File | Rows | Cols | Primary / Composite Key | Grain |
|---|---:|---:|---|---|
| `orders_clean.csv` | 99,441 | 27 | `order_id` | 1 row per order |
| `customers_clean.csv` | 99,441 | 14 | `customer_id` | 1 row per order-specific customer record |
| `order_items_clean.csv` | 112,650 | 13 | `(order_id, order_item_id)` | 1 row per order line item |
| `payments_clean.csv` | 103,886 | 10 | `(order_id, payment_sequential)` | 1 row per payment record |
| `reviews_clean.csv` | 99,224 | 16 | `(review_id, order_id)` | 1 row per review–order pair |
| `products_clean.csv` | 32,951 | 16 | `product_id` | 1 row per product |
| `sellers_clean.csv` | 3,095 | 9 | `seller_id` | 1 row per seller |
| `category_translation_clean.csv` | 74 | 3 | `product_category_name` | 1 row per Portuguese category key |
| `geolocation_clean.csv` | 738,332 | 9 | *(observation table)* | 1 row per exact-deduplicated coordinate record |
| `geography_lookup.csv` | 19,177 | 13 | `zip_code_prefix` | 1 row per unique 5-char zip prefix (geo + fallback) |

---

## Key Derived & Standardized Fields by Table

### 1. `orders_clean.csv` (27 cols)
- **Original fields (standardized):** `order_id`, `customer_id`, `order_status` (lowercase), `order_purchase_timestamp`, `order_approved_at`, `order_delivered_carrier_date`, `order_delivered_customer_date`, `order_estimated_delivery_date`.
- **Derived status & quality flags:** `is_delivered`, `is_canceled`, `is_unavailable`, `has_missing_required_timestamp`, `is_delivered_missing_date`, `is_non_delivered_with_delivery_date`, `has_carrier_before_approved`, `has_carrier_before_purchase`, `has_delivery_before_carrier`, `has_chronological_anomaly`.
- **Derived SLA & duration fields:** `delivery_duration_days` (float, 4dp; NULL if no delivery date), `is_delivery_duration_valid`, `is_delivery_outlier_gt_60d`, `is_eligible_for_delivery_kpi`, `is_late_delivery` (primary **calendar-date** rule; **NULL when ineligible**), `is_late_delivery_exact_ts` (sensitivity rule).
- **Derived period flags:** `purchase_year_month` (`YYYY-MM`), `is_complete_reporting_month` (`2017-02..2018-08`), `is_yoy_comparable_month` (Feb–Aug within complete window).

### 2. `customers_clean.csv` (14 cols)
- `customer_id` (PK), `customer_unique_id` (persistent entity key), `customer_zip_code_prefix` (5-char string), `is_valid_zip_prefix`, `customer_city` (normalized ASCII), `customer_city_raw`, `customer_state` (uppercase 2-letter), `customer_macro_region` (IBGE 5 regions), `is_valid_state`, `has_geo_lookup_match`, `customer_total_orders_all`, `customer_has_multiple_zips`, `customer_has_multiple_cities`, `customer_has_multiple_states`.

### 3. `order_items_clean.csv` (13 cols)
- `order_id`, `order_item_id`, `product_id`, `seller_id`, `shipping_limit_date`, `price`, `freight_value`, `shipping_limit_gap_days`, `is_non_positive_price`, `is_negative_freight`, `is_shipping_limit_future_outlier` (`>= 2019-01-01`), `is_shipping_limit_gap_gt_60d`, `is_shipping_limit_outlier`.

### 4. `payments_clean.csv` (10 cols)
- `order_id`, `payment_sequential`, `payment_type`, `payment_installments`, `payment_value`, `is_zero_payment`, `is_negative_payment`, `is_zero_installments`, `is_undefined_payment_type`, `is_split_payment_order`.

### 5. `reviews_clean.csv` (16 cols)
- `review_id`, `order_id`, `review_score`, `review_comment_title`, `review_comment_message`, `review_creation_date`, `review_answer_timestamp`, `is_valid_review_score`, `has_comment_title`, `has_comment_message`, `is_shared_review_id`, `is_multi_review_order`, `has_answer_before_creation`, `is_created_before_purchase`, `is_created_before_delivery`, `review_response_hours`.

### 6. `products_clean.csv` (16 cols)
- `product_id`, `product_category_name_raw`, `product_category_name` (lowercase; `unknown` if null), `product_category_name_english` (`Unknown` if null; 2 manual labels), `translation_source` (`official` / `manual` / `system_unknown`), `is_category_missing_raw`, `is_category_manually_mapped`, `product_name_length` *(typo fixed)*, `product_description_length` *(typo fixed)*, `product_photos_qty`, `product_weight_g` *(raw preserved)*, `product_length_cm`, `product_height_cm`, `product_width_cm`, `is_invalid_weight`, `has_missing_dimension`.

### 7. `sellers_clean.csv` (9 cols)
- `seller_id`, `seller_zip_code_prefix` (5-char string), `is_valid_zip_prefix`, `seller_city` (normalized), `seller_city_raw`, `seller_state`, `seller_macro_region`, `is_valid_state`, `has_geo_lookup_match`.

### 8. `category_translation_clean.csv` (3 cols)
- `product_category_name` (`71` official + `2` manual + `1` `unknown` = `74`), `product_category_name_english`, `translation_source`.

### 9. `geolocation_clean.csv` (9 cols)
- Exact-deduplicated coordinate observation table (`738,332` rows): `geolocation_zip_code_prefix` (5-char string), `is_valid_zip_prefix`, `geolocation_lat`, `geolocation_lng`, `is_valid_brazil_coord`, `geolocation_city`, `geolocation_city_raw`, `geolocation_state`, `is_valid_state`.

### 10. `geography_lookup.csv` (13 cols)
- Consolidated lookup (`19,177` unique zip prefixes: `19,015` from geo + `162` deduplicated fallback from customers/sellers): `zip_code_prefix`, `representative_city`, `representative_state`, `macro_region`, `median_lat`, `median_lng`, `valid_coord_count`, `total_obs_count`, `has_city_conflict`, `has_state_conflict`, `has_geo_conflict`, `has_coordinates`, `source_status` (`geolocation` / `fallback_customer_seller`).
