# Proposed Cleaning & Preprocessing Rules — CommerceIQ (Phase 3 Blueprint)

> **Status:** Proposal Only — **Not Implemented** in Phase 2.  
> Every rule below traces directly to verified empirical findings in [`reports/phase_2/DATA_QUALITY_ISSUES.csv`](../reports/phase_2/DATA_QUALITY_ISSUES.csv) and [`reports/PHASE_2_REPORT.md`](../reports/PHASE_2_REPORT.md).  
> **Raw Data Rule:** `data/raw/*.csv` must remain **100% untouched**. All transformations must write to a separate `data/staging/` (or `data/processed/`) layer and/or PostgreSQL `staging`/`dw` schemas.

---

## 1. Ingestion & Encoding Standardization Rules

| Rule ID | Target Dataset | Proposed Rule | Linked Issue(s) |
|---|---|---|---|
| **CLN-01** | `product_category_name_translation` | Read strictly with `encoding="utf-8-sig"` so the UTF-8 BOM (`\ufeff`) never corrupts the first column header. | `DQ-017` |
| **CLN-02** | `customers`, `sellers`, `geolocation` | Read all `*_zip_code_prefix` fields as **strings**, strip whitespace, and left-pad with `'0'` to **exact length 5** (e.g., `1037` → `'01037'`). Affects `4,354` geo, `3,869` customer, and `831` seller prefixes. | `DQ-005` |
| **CLN-03** | `olist_products_dataset` | Standardize misspelled column names in staging/DW: `product_name_lenght` → `product_name_length`, `product_description_lenght` → `product_description_length`. | `DQ-014` |
| **CLN-04** | All date/timestamp columns | Parse explicitly as timezone-naive timestamps (`YYYY-MM-DD HH:MM:SS`, verifying `0` parse failures). Keep `order_estimated_delivery_date` flagged as midnight date-only semantics. | General hygiene |

---

## 2. Geolocation Consolidation Rules

| Rule ID | Target Dataset | Proposed Rule | Linked Issue(s) |
|---|---|---|---|
| **CLN-05** | `olist_geolocation_dataset` | **Step 1 — Exact Deduplication:** Drop exact duplicate rows on `(zip_code_prefix, lat, lng, city, state)` (`1,000,163` → `738,332` rows; removes `261,831` exact duplicates). | `DQ-001` |
| **CLN-06** | `olist_geolocation_dataset` | **Step 2 — Coordinate Outlier Flagging/Filtering:** Flag the `31` rows outside Brazil's bounding box (`lat` in `[-34.0, 5.5]`, `lng` in `[-74.5, -32.0]`) and exclude them *only* from centroid calculation (keep count logged). | `DQ-003` |
| **CLN-07** | `olist_geolocation_dataset`, `customers`, `sellers` | **Step 3 — City Name Normalization:** Create normalized `city_clean` (lowercase, trimmed, collapsed whitespace, ASCII accent-folded) while preserving raw city text if desired. Reduces geo city variants from `8,011` → `5,966` and seller variants from `611` → `606`. | `DQ-004` |
| **CLN-08** | `olist_geolocation_dataset` | **Step 4 — Aggregate to 1 Row per Zip Prefix (`19,015` rows):** Use **median** `lat`/`lng` (robust to residual outliers), **mode** of normalized `city_clean` (tie-break deterministically/alphabetically), and **mode** of `state`. Flag the `548` prefixes with >1 normalized city and `8` prefixes with >1 state. | `DQ-002`, `DQ-004` |
| **CLN-09** | `dim_geography` | **Step 5 — Unmatched Customer/Seller Zips:** Perform `LEFT JOIN` from customer/seller zip prefixes; retain unmatched prefixes (`157` customer / `278` rows; `7` seller / `7` rows) with `NULL` coordinates and `has_geo_coords = FALSE` (do **not** drop orders!). Add IBGE 5 macro-regions (`North`, `Northeast`, `Central-West`, `Southeast`, `South`). | `DQ-006` |

---

## 3. Orders & Lifecycle Timestamp Rules

| Rule ID | Target Dataset | Proposed Rule | Linked Issue(s) |
|---|---|---|---|
| **CLN-10** | `olist_orders_dataset` | **Preserve all `99,441` orders** regardless of `order_status`. Do **not** impute missing lifecycle timestamps (`approved_at`, `carrier_date`, `delivered_customer_date`) for non-delivered orders — they are legitimate lifecycle states. | `DQ-011`, `DQ-023` |
| **CLN-11** | `olist_orders_dataset` | Add explicit boolean quality/eligibility flags instead of deleting rows: `is_delivered_valid_ts` (`status = 'delivered'` AND `delivered_customer_date IS NOT NULL`; excludes the `8` missing-date delivered orders from SLA math), `has_chronology_anomaly` (flags `carrier < approved` [`1,359`], `carrier < purchase` [`166`], `delivery < carrier` [`23`], and `non_delivered_with_delivered_date` [`6`]), and `is_delivery_outlier_gt_60d` (`306` rows). | `DQ-009`, `DQ-010`, `DQ-012` |
| **CLN-12** | `dim_date` / `fact_orders` | Add calendar-completeness flag `is_complete_month` (`TRUE` strictly for **`2017-02` through `2018-08`**, `19` months with 100% active calendar days; `FALSE` for `2016-09`, `2016-10`, `2016-12`, `2017-01`, `2018-09`, `2018-10`). Add `is_yoy_comparable` (`TRUE` for Feb–Aug 2017 & 2018). | `DQ-008` |
| **CLN-13** | `fact_orders` (SLA rule) | Standardize and document **one primary late-delivery definition** (recommend **date-only** comparison `DATE(delivered) > DATE(estimated)` = `6.77%`, because `order_estimated_delivery_date` is stored strictly at `00:00:00` midnight — retain exact-timestamp flag = `8.11%` as a documented sensitivity check!). | Phase 2 insight |

---

## 4. Customers, Products, Items, Payments & Reviews Rules

| Rule ID | Target Dataset | Proposed Rule | Linked Issue(s) |
|---|---|---|---|
| **CLN-14** | `olist_customers_dataset` | Preserve **both** `customer_id` (transactional join key to `orders`) and `customer_unique_id` (persistent shopper entity key). Enforce automated assertion: `COUNT(DISTINCT customer_unique_id) < COUNT(DISTINCT customer_id)`. Address `250` multi-zip / `122` multi-city / `39` multi-state persistent customers during Phase 4 (`dim_customers` grain decision: recommend **either** order-snapshot location on `fact_orders` + latest-order location on `dim_customers` keyed by `customer_unique_id`). | `DQ-007`, `DQ-026` |
| **CLN-15** | `olist_products_dataset` + translation | Use `LEFT JOIN` to translation table. Assign `610` null-category products (`R$170,726.63` / `1.29%` delivered GMV) to `category_english = 'unknown'`. Map the 2 verified unmapped Portuguese categories transparently using documented manual mapping (`pc_gamer` → `'pc_gamer'`, `portateis_cozinha_e_preparadores_de_alimentos` → `'small_appliances_kitchen_food_prep'`), flagging `is_category_manually_mapped = TRUE`. | `DQ-015`, `DQ-016` |
| **CLN-16** | `olist_products_dataset` | Set `product_weight_g <= 0` (`4` rows) to `NULL` in staging (or flag `has_invalid_weight = TRUE`) and keep the `2` null-dimension products retained (never drop products). | `DQ-018` |
| **CLN-17** | `olist_order_items_dataset` | Preserve all `112,650` rows. Flag the `4` rows with `shipping_limit_date >= '2019-01-01'` (all belonging to seller `7a241947449cc45dbfda4f9d0798d9d0`, gap `1,052–1,056` days!) and the `12` rows with gap `> 60` days via `is_shipping_limit_outlier = TRUE`. Exclude flagged rows from seller dispatch-compliance SLA calculations. | `DQ-013` |
| **CLN-18** | `olist_order_payments_dataset` | Preserve all `103,886` rows. Do **not** alter `payment_value` to force reconciliation with `price + freight_value`. Flag `payment_type = 'not_defined'` (`3` rows), `payment_value = 0` (`9` rows), and `payment_installments = 0` (`2` rows). Flag the `1` delivered order without payment (`bfbd0f9bdef84302105ad712db648a6c`) and preserve non-delivered payment deltas transparently (`DQ-022`, `DQ-024`). | `DQ-021`, `DQ-022`, `DQ-024` |
| **CLN-19** | `olist_order_reviews_dataset` | Preserve all `99,224` rows keyed by composite **`(review_id, order_id)`** (never `review_id` alone or `order_id` alone!). Add derived boolean flags: `is_shared_review_id` (`1,603` rows / `789` IDs), `is_multi_review_order` (`1,098` rows / `547` orders), `has_comment_title`, `has_comment_message`, and `is_created_before_delivery` (`8,319` delivered rows — valid Olist survey timing). Drop free-text comment bodies only from BI import view (keep in staging/archive if desired, unused in core BI). | `DQ-019`, `DQ-020`, `DQ-025` |

---

## 5. Out-of-Scope Transformations (Explicitly NOT Doing in Phase 3)

- Do **not** impute missing review scores or missing customer comments.
- Do **not** perform Portuguese NLP / text translation on `review_comment_title` or `review_comment_message`.
- Do **not** invent product names, unit costs, margins, or FX conversions.
- Do **not** silently drop `canceled`, `unavailable`, or unmatched-order rows.
- Do **not** delete repeat orders or collapse multi-item / multi-payment rows into a single table.
