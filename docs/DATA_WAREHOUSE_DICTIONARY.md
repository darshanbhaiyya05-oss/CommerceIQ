# Data Warehouse Dictionary — CommerceIQ (`dw` Schema)

Every column matches [`database/02_create_dimensions.sql`](../database/02_create_dimensions.sql) and [`database/03_create_fact_tables.sql`](../database/03_create_fact_tables.sql).

---

## 1. `dw.dim_date` (Expected: `852` rows — `2016-09-01` to `2018-12-31`)

| Column | Type | Nullable | Key Role | Business Meaning | Source / Transformation |
|---|---|---|---|---|---|
| `date_key` | `DATE` | NO | PK | Calendar date | Generated continuous series (`generate_series`) |
| `year_num` | `SMALLINT` | NO | — | Calendar year | `EXTRACT(YEAR FROM date_key)` |
| `quarter_num` | `SMALLINT` | NO | — | Quarter `1..4` | `EXTRACT(QUARTER FROM date_key)` |
| `year_quarter` | `CHAR(7)` | NO | — | Label `YYYY-Q#` | Formatted year + quarter |
| `month_num` | `SMALLINT` | NO | — | Month `1..12` | `EXTRACT(MONTH FROM date_key)` |
| `month_name` | `VARCHAR(12)` | NO | — | Full English month name | `TO_CHAR(..., 'FMMonth')` |
| `month_short` | `CHAR(3)` | NO | — | Abbreviated month name | `TO_CHAR(..., 'Mon')` |
| `year_month` | `CHAR(7)` | NO | — | Label `YYYY-MM` | `TO_CHAR(..., 'YYYY-MM')` |
| `week_of_year` | `SMALLINT` | NO | — | ISO week number | `EXTRACT(WEEK FROM date_key)` |
| `day_of_month` | `SMALLINT` | NO | — | Day `1..31` | `EXTRACT(DAY FROM date_key)` |
| `day_of_week_iso` | `SMALLINT` | NO | — | `1=Mon .. 7=Sun` | `EXTRACT(ISODOW FROM date_key)` |
| `day_name` | `VARCHAR(12)` | NO | — | Weekday name | `TO_CHAR(..., 'FMDay')` |
| `is_weekend` | `BOOLEAN` | NO | — | Sat/Sun indicator | `day_of_week_iso IN (6, 7)` |
| `is_complete_reporting_month` | `BOOLEAN` | NO | — | Complete Phase 2 window | `year_month BETWEEN '2017-02' AND '2018-08'` |
| `is_yoy_comparable_month` | `BOOLEAN` | NO | — | YoY-valid months | `is_complete_reporting_month AND month_num BETWEEN 2 AND 8` |

## 2. `dw.dim_order_status` (Expected: `8` rows)

| Column | Type | Nullable | Key Role | Business Meaning | Source / Transformation |
|---|---|---|---|---|---|
| `order_status` | `VARCHAR(20)` | NO | PK | Normalized status code | Static seed matching 8 observed Olist statuses |
| `status_group` | `VARCHAR(20)` | NO | — | `Completed`/`In-Progress`/`Failed` | Business grouping |
| `is_delivered` | `BOOLEAN` | NO | — | Delivered status flag | `order_status = 'delivered'` |
| `is_canceled` | `BOOLEAN` | NO | — | Canceled status flag | `order_status = 'canceled'` |
| `is_unavailable` | `BOOLEAN` | NO | — | Unavailable status flag | `order_status = 'unavailable'` |
| `is_gmv_eligible` | `BOOLEAN` | NO | — | Primary GMV inclusion rule | `TRUE` strictly for `delivered` |
| `status_sort_order` | `SMALLINT` | NO | — | Deterministic BI sort order | Static `1..8` |

## 3. `dw.dim_geography` (Expected: `19,177` rows)

| Column | Type | Nullable | Key Role | Business Meaning | Source Column |
|---|---|---|---|---|---|
| `zip_code_prefix` | `VARCHAR(5)` | NO | PK | 5-digit zero-padded Brazilian CEP prefix | `staging.geography_lookup.zip_code_prefix` |
| `representative_city` | `VARCHAR(60)` | NO | — | Deterministic mode normalized city | `representative_city` |
| `representative_state` | `CHAR(2)` | NO | — | Deterministic mode 2-letter state | `representative_state` |
| `macro_region` | `VARCHAR(20)` | NO | — | Official IBGE 5 macro-regions | `macro_region` |
| `median_lat` | `DOUBLE PRECISION` | YES | — | Median valid latitude (NULL if none/fallback) | `median_lat` |
| `median_lng` | `DOUBLE PRECISION` | YES | — | Median valid longitude (NULL if none/fallback) | `median_lng` |
| `valid_coord_count` | `INTEGER` | NO | — | Valid Brazil-bounds coordinate count | `valid_coord_count` |
| `total_obs_count` | `INTEGER` | NO | — | Deduped raw observation count | `total_obs_count` |
| `has_city_conflict` | `BOOLEAN` | NO | — | >1 normalized city in prefix (`524`) | `has_city_conflict` |
| `has_state_conflict` | `BOOLEAN` | NO | — | >1 state in prefix (`8`) | `has_state_conflict` |
| `has_geo_conflict` | `BOOLEAN` | NO | — | City or state conflict (`529`) | `has_geo_conflict` |
| `has_coordinates` | `BOOLEAN` | NO | — | Non-null lat/lng flag (`19,011` true) | `has_coordinates` |
| `source_status` | `VARCHAR(30)` | NO | — | `geolocation` vs. `fallback_customer_seller` | `source_status` |

## 4. `dw.dim_customers` (Expected: `96,096` rows)

| Column | Type | Nullable | Key Role | Business Meaning | Source / Transformation |
|---|---|---|---|---|---|
| `customer_unique_id` | `VARCHAR(32)` | NO | PK | Persistent shopper ID | `staging.customers.customer_unique_id` |
| `first_purchase_date_key` | `DATE` | YES | FK → `dim_date` | Earliest order purchase date | `MIN(order_purchase_timestamp)::DATE` |
| `latest_purchase_date_key` | `DATE` | YES | FK → `dim_date` | Most recent order purchase date | `MAX(order_purchase_timestamp)::DATE` |
| `latest_zip_code_prefix` | `VARCHAR(5)` | NO | FK → `dim_geography` | Latest observed zip prefix *(not historical!)* | `ROW_NUMBER()` by `purchase_ts DESC, order_id DESC` |
| `latest_city` | `VARCHAR(60)` | NO | — | Latest observed normalized city | Same latest-order rule |
| `latest_state` | `CHAR(2)` | NO | — | Latest observed state | Same latest-order rule |
| `latest_macro_region` | `VARCHAR(20)` | NO | — | Latest observed IBGE region | Same latest-order rule |
| `total_orders_all` | `INTEGER` | NO | — | Total orders placed (all statuses) | `COUNT(DISTINCT order_id)` |
| `has_multiple_zips` | `BOOLEAN` | NO | — | Buyer used >1 zip prefix (`250`) | `customer_has_multiple_zips` |
| `has_multiple_cities` | `BOOLEAN` | NO | — | Buyer used >1 city (`122`) | `customer_has_multiple_cities` |
| `has_multiple_states` | `BOOLEAN` | NO | — | Buyer used >1 state (`39`) | `customer_has_multiple_states` |

## 5. `dw.dim_products` (Expected: `32,951` rows)

| Column | Type | Nullable | Key Role | Business Meaning | Source Column (`staging.products`) |
|---|---|---|---|---|---|
| `product_id` | `VARCHAR(32)` | NO | PK | Unique product identifier | `product_id` |
| `product_category_name_raw` | `VARCHAR(60)` | YES | — | Original Portuguese category (NULL for `610`) | `product_category_name_raw` |
| `product_category_name` | `VARCHAR(60)` | NO | — | Standardized PT key (`unknown` if null) | `product_category_name` |
| `category_english` | `VARCHAR(60)` | NO | — | Display English label (`Unknown` if null) | `product_category_name_english` |
| `translation_source` | `VARCHAR(20)` | NO | — | `official` / `manual` / `system_unknown` | `translation_source` |
| `is_category_missing_raw` | `BOOLEAN` | NO | — | Raw category was NULL (`610`) | `is_category_missing_raw` |
| `is_category_manually_mapped` | `BOOLEAN` | NO | — | Manual EN mapping (`13`) | `is_category_manually_mapped` |
| `product_name_length` | `INTEGER` | YES | — | Title char length *(typo fixed)* | `product_name_length` |
| `product_description_length` | `INTEGER` | YES | — | Description char length *(typo fixed)* | `product_description_length` |
| `product_photos_qty` | `INTEGER` | YES | — | Listing photo count | `product_photos_qty` |
| `product_weight_g` | `NUMERIC(10,2)` | YES | — | Raw package weight (g; preserves `0`) | `product_weight_g` |
| `product_length_cm` / `height_cm` / `width_cm` | `NUMERIC(8,2)` | YES | — | Package dimensions (cm) | Same |
| `is_invalid_weight` | `BOOLEAN` | NO | — | Weight is NULL or `<= 0` (`6`) | `is_invalid_weight` |
| `has_missing_dimension` | `BOOLEAN` | NO | — | Any weight/dim is NULL (`2`) | `has_missing_dimension` |

## 6. `dw.dim_sellers` (Expected: `3,095` rows)

| Column | Type | Nullable | Key Role | Business Meaning | Source Column (`staging.sellers`) |
|---|---|---|---|---|---|
| `seller_id` | `VARCHAR(32)` | NO | PK | Unique seller identifier | `seller_id` |
| `seller_zip_code_prefix` | `VARCHAR(5)` | NO | FK → `dim_geography` | 5-char seller CEP prefix | `seller_zip_code_prefix` |
| `seller_city` | `VARCHAR(60)` | NO | — | Original normalized seller city | `seller_city` |
| `seller_state` | `CHAR(2)` | NO | — | Original seller state (`23` states) | `seller_state` |
| `seller_macro_region` | `VARCHAR(20)` | NO | — | IBGE region | `seller_macro_region` |
| `has_geo_lookup_match` | `BOOLEAN` | NO | — | True if present in geo (`3,088`) | `has_geo_lookup_match` |

## 7. `dw.fact_orders` (Expected: `99,441` rows — 1 row / `order_id`)

Contains PK `order_id`, UK `customer_id`, FKs (`customer_unique_id`, `order_status`, `order_zip_code_prefix`, `purchase_date_key`, nullable `approved_date_key`, `carrier_date_key`, `delivered_date_key`, `estimated_date_key`), historical order-time `order_city`/`order_state`/`order_macro_region`, all 5 lifecycle timestamps, `delivery_duration_days` (`NUMERIC(10,4)`), nullable `is_late_delivery` (calendar-date SLA) & `is_late_delivery_exact_ts` (sensitivity), and all 11 quality/anomaly/period flags mirrored from `staging.orders`. *(Full column list in [`database/03_create_fact_tables.sql`](../database/03_create_fact_tables.sql).)*

## 8. `dw.fact_order_items` (Expected: `112,650` rows — 1 row / `(order_id, order_item_id)`)

Composite PK `(order_id, order_item_id)`, FKs (`order_id`, `product_id`, `seller_id`, `customer_unique_id`, `order_status`, `order_zip_code_prefix`, `purchase_date_key`), `shipping_limit_date` (`TIMESTAMP`, no FK to `dim_date`), exact `price` (`NUMERIC(12,2)`, `> 0`) & `freight_value` (`NUMERIC(12,2)`, `>= 0`), `shipping_limit_gap_days`, and 3 shipping-limit outlier flags.

## 9. `dw.fact_payments` (Expected: `103,886` rows — 1 row / `(order_id, payment_sequential)`)

Composite PK `(order_id, payment_sequential)`, FKs (`order_id`, `customer_unique_id`, `order_status`, `order_zip_code_prefix`, `purchase_date_key` — **no** product/seller FK), `payment_type`, `payment_installments` (`>= 0`), exact `payment_value` (`NUMERIC(12,2)`, `>= 0`), and 4 payment edge-case/split flags.

## 10. `dw.fact_reviews` (Expected: `99,224` rows — 1 row / `(review_id, order_id)`)

Composite PK `(review_id, order_id)`, FKs (`order_id`, `customer_unique_id`, `order_status`, `order_zip_code_prefix`, `purchase_date_key`, `review_creation_date_key`, `review_answer_date_key` — **no** product/seller FK), `review_score` (`SMALLINT`, `1..5`), creation/answer timestamps, `review_response_hours`, and 7 presence/M:N/timing flags. *(Free-text comments stay in `staging.reviews` only.)*
