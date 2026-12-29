# CommerceIQ — Phase 1 Completion Report: Dataset Acquisition & Source Verification

**Date:** `2026-12-24`  
**Project Root:** `<PROJECT_ROOT>`  
**Phase Status:** **PHASE 1 COMPLETED — READY FOR PHASE 2**

---

## A. Executive Summary

Phase 1 established the clean project foundation and verified raw data layer for **CommerceIQ**. Specifically:

1. **Workspace & environment inspected:** Confirmed no pre-existing `CommerceIQ` directory, verified Python (`3.14.7`), Git (`2.52.0.windows.1`), and PostgreSQL (`18.6`, running service), and noted that Power BI Desktop is not currently installed (manual installation needed prior to Phase 8).
2. **Minimal project structure created:** Created `data/raw/`, `docs/`, `scripts/`, `reports/`, `.gitignore`, and initial `README.md`.
3. **Official dataset acquired & verified:** Downloaded all **9 official CSV files** of the *Brazilian E-Commerce Public Dataset by Olist* directly from Kaggle's official public API v1 endpoint, extracted them untouched into `data/raw/`, verified exact byte-for-byte sizes against Kaggle's published file manifest, generated SHA-256 checksums, validated encodings/delimiters/readability, and inspected schemas, candidate keys, and date ranges.
4. **Documentation created:** Produced `docs/DATA_SOURCE.md`, `docs/DATA_DICTIONARY.md`, `docs/DATASET_MANIFEST.csv`, and `scripts/verify_raw_data.py` (read-only verifier).

No raw data records were modified, cleaned, deduplicated, or imputed. No database, ETL pipeline, analytical SQL, dashboard, or ML code was created. **The project is ready for Phase 2 (Data Profiling & Exploratory Data Analysis) upon approval.**

---

## B. Environment Status

| Tool / Component | Status | Version / Details | Action Needed |
|---|---|---|---|
| **Operating System** | Available | Windows | None |
| **Python (`python`)** | Available | `3.14.7` (`py` launcher also sees `3.14.2`) | None |
| **Core Python Libraries** | Available | `pandas 3.1.2`, `numpy 2.5.4`, `requests` | None for Phase 1–2 |
| **DB/Kaggle Python Libraries** | Not installed | `psycopg2`, `sqlalchemy`, `kaggle`, `kagglehub` missing | Install `psycopg2` / `sqlalchemy` before Phase 5 (optional: `kaggle` not needed) |
| **Git** | Available | `2.52.0.windows.1` (global user configured) | `git init` deferred until approved; not pushed |
| **PostgreSQL** | **Available & Running** | `psql (PostgreSQL) 18.6` (`C:\Program Files\PostgreSQL\18\bin\psql.exe`, service `postgresql-x64-18` running) | Ready for Phase 4–5 |
| **Power BI Desktop** | **Not Detected** | Not found in `Program Files`, `Program Files (x86)`, or Microsoft Store Appx packages | Manual install needed before **Phase 8** (not required for Phase 2–7) |
| **Kaggle Credentials** | Not Configured | No `kaggle.json` / `KAGGLE_USERNAME` | Not required—official public API v1 download succeeded cleanly |
| **Unrelated Existing Files** | Observed (Untouched) | `scratch/` holds unrelated projects; `Downloads/archive.zip` contains an unrelated boardgame dataset | Left untouched |

---

## C. Final Project Directory Structure

```text
CommerceIQ/
│
├── data/
│   └── raw/                              # Immutable official Olist CSV files (9 files, gitignored)
│       ├── olist_customers_dataset.csv
│       ├── olist_geolocation_dataset.csv
│       ├── olist_order_items_dataset.csv
│       ├── olist_order_payments_dataset.csv
│       ├── olist_order_reviews_dataset.csv
│       ├── olist_orders_dataset.csv
│       ├── olist_products_dataset.csv
│       ├── olist_sellers_dataset.csv
│       └── product_category_name_translation.csv
│
├── docs/
│   ├── DATA_DICTIONARY.md                # Preliminary raw-layer schema, dtypes, keys & relationships
│   ├── DATA_SOURCE.md                    # Official provenance, license, storage policy & limitations
│   └── DATASET_MANIFEST.csv              # Machine-readable inventory with sizes, shapes & SHA-256
│
├── reports/
│   └── PHASE_1_REPORT.md                 # This Phase 1 completion report
│
├── scripts/
│   └── verify_raw_data.py                # Read-only inventory, checksum, schema & coverage verifier
│
├── .gitignore                            # Excludes raw data, archives, secrets, caches, venvs & IDE files
└── README.md                             # Project overview, stack, source, status & acquisition steps
```

---

## D. Dataset Acquisition Report

| Attribute | Verified Value |
|---|---|
| **Official Source URL** | https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce |
| **Dataset Title** | Brazilian E-Commerce Public Dataset by Olist |
| **Publisher / Owner** | Olist (`olistbr`) |
| **Creator** | Francisco Magioli |
| **Kaggle Dataset ID** | `55151` |
| **Current Version** | Version `2` (`lastUpdated: 2021-10-01T19:08:27.97Z`) |
| **License** | `CC BY-NC-SA 4.0` (Attribution–NonCommercial–ShareAlike 4.0 International) |
| **Download Status** | **Succeeded** (all 9 expected files extracted; zero missing/unexpected) |
| **Archive Size** | `44,717,580` bytes (`42.65 MiB`) — temporary ZIP deleted after extraction |
| **Total Extracted Size** | `126,186,995` bytes (`120.34 MiB`) — exact match with Kaggle API `totalBytes` |
| **Acquisition Method** | Official Kaggle public API v1 download endpoint (HTTP 302 to Kaggle GCS bundle); no authentication bypass or unofficial mirrors used |
| **Attribution Requirements** | Credit Olist and link the official Kaggle source; non-commercial portfolio use permitted; raw CSVs excluded from GitHub |

---

## E. Actual Dataset Inventory

Exact values verified directly by `scripts/verify_raw_data.py` (see `docs/DATASET_MANIFEST.csv` for full SHA-256 hashes):

| File | Actual Rows | Actual Columns | File Size (Bytes / MiB) | Exact Dupes | Verification Status |
|---|---:|---:|---:|---:|---|
| `olist_orders_dataset.csv` | 99,441 | 8 | 17,654,914 (16.84 MiB) | 0 | VERIFIED |
| `olist_customers_dataset.csv` | 99,441 | 5 | 9,033,957 (8.62 MiB) | 0 | VERIFIED |
| `olist_order_items_dataset.csv` | 112,650 | 7 | 15,438,671 (14.72 MiB) | 0 | VERIFIED |
| `olist_order_payments_dataset.csv` | 103,886 | 5 | 5,777,138 (5.51 MiB) | 0 | VERIFIED |
| `olist_order_reviews_dataset.csv` | 99,224 | 7 | 14,451,670 (13.78 MiB) | 0 | VERIFIED |
| `olist_products_dataset.csv` | 32,951 | 9 | 2,379,446 (2.27 MiB) | 0 | VERIFIED |
| `olist_sellers_dataset.csv` | 3,095 | 4 | 174,703 (0.17 MiB) | 0 | VERIFIED |
| `olist_geolocation_dataset.csv` | 1,000,163 | 5 | 61,273,883 (58.44 MiB) | 261,831 | VERIFIED |
| `product_category_name_translation.csv` | 71 | 2 | 2,613 (0.00 MiB) | 0 | VERIFIED |

---

## F. Schema Understanding

- **Verified Unique Single-Column Keys (0 nulls):** `orders.order_id`, `orders.customer_id`, `customers.customer_id`, `products.product_id`, `sellers.seller_id`, `translation.product_category_name`, `translation.product_category_name_english`.
- **Verified Unique Composite Keys (0 duplicate rows):**
  - `order_items`: (`order_id`, `order_item_id`) — `112,650` rows across `98,666` distinct orders.
  - `order_payments`: (`order_id`, `payment_sequential`) — `103,886` rows across `99,440` distinct orders.
  - `order_reviews`: (`review_id`, `order_id`) — `99,224` rows across `98,410` distinct `review_id`s and `98,673` distinct `order_id`s.
- **Confirmed Non-Unique Entity / Lookup Keys:**
  - `customers.customer_unique_id`: `96,096` distinct across `99,441` order-linked rows (confirming `customer_id ≠ customer_unique_id`!).
  - `geolocation.geolocation_zip_code_prefix`: `19,015` distinct across `1,000,163` rows (`261,831` exact duplicate rows).
- **Unexpected / Notable Schema Details Confirmed:**
  - `product_category_name_translation.csv` has a **UTF-8 BOM (`utf-8-sig`)**.
  - Raw typo columns confirmed in `olist_products_dataset.csv`: `product_name_lenght` and `product_description_lenght`.
  - **73 distinct non-null categories** in `products` vs. **71 translation rows** (2 unmapped categories expected).
  - Zip-code prefixes (`customer_zip_code_prefix`, `seller_zip_code_prefix`, `geolocation_zip_code_prefix`) parse as `int64`, risking loss of leading zeros on 5-digit Brazilian CEPs.
  - `sellers` covers **23** states vs. **27** states in `customers` and `geolocation`.
  - Pandas `3.1.2` infers text columns using the native `str` dtype.
- **Conceptual Source Relationships:** Documented in `docs/DATA_DICTIONARY.md` highlighting 1:N fan-out risks (`order_items`, `payments`), M:N review edge case (`review_id` shared across orders / multiple reviews per order), N:M raw geolocation join risk, and `LEFT JOIN` necessity for `category_translation` and optional order child tables.

---

## G. Dataset Integrity Results

- **Readability & File Checks:** All 9 files exist, are non-empty, have valid headers, use comma `,` delimiters, and decode cleanly (UTF-8 for 8 files; UTF-8 with BOM for `product_category_name_translation.csv`).
- **CSV vs. Pandas Row-Count Parity:** Exact match (`csv.reader` record count == `pandas.read_csv` row count) on **all 9 files**—confirming quoted multiline review comments parse without corruption.
- **Official Size Parity:** Every file's byte count matches Kaggle's API file metadata exactly (`126,186,995` total bytes).
- **SHA-256 Checksums:** Recorded for all 9 files in `docs/DATASET_MANIFEST.csv` for immutable verification going forward.
- **Date Parse Failures:** `0` parse failures across all 8 date/timestamp columns.
- **Historical Coverage:**
  - `order_purchase_timestamp`: `2016-09-04 21:15:19` → `2018-10-17 17:30:18` (years `2016–2018`)
  - `order_approved_at`: `2016-09-15 12:16:38` → `2018-09-03 17:40:06` (`160` nulls)
  - `order_delivered_carrier_date`: `2016-10-08 10:34:01` → `2018-09-11 19:48:28` (`1,783` nulls)
  - `order_delivered_customer_date`: `2016-10-11 13:46:32` → `2018-10-17 13:22:46` (`2,965` nulls)
  - `order_estimated_delivery_date`: `2016-09-30 00:00:00` → `2018-11-12 00:00:00`
  - `shipping_limit_date`: `2016-09-19 00:15:34` → **`2020-04-09 22:35:08`** (unexpected year `2020`!)
  - `review_creation_date`: `2016-10-02 00:00:00` → `2018-08-31 00:00:00`
  - `review_answer_timestamp`: `2016-10-07 18:32:28` → `2018-10-29 12:27:35`

---

## H. Project Module Feasibility

| Project Module | Required Data | Available Data | Feasibility | Limitations |
|---|---|---|---|---|
| **Executive Analytics** | Orders, statuses, prices, freight, payments, timestamps | `orders`, `order_items`, `order_payments`, `customers` | **Supported** | BRL only; no profit/margin; define partial boundary months in Phase 2 |
| **Sales and Growth** | Timestamped item prices, statuses | `orders`, `order_items` | **Supported** | YoY limited to overlapping complete months (verify in Phase 2) |
| **Customer Analytics** | Persistent customer ID, spend, geo | `customers` (`customer_unique_id`), `orders`, `order_items` | **Supported** | Observed-period spend only (no true future CLV) |
| **Customer Retention** | Repeat timestamps per `customer_unique_id` | `customers`, `orders` (`96,096` unique buyers across `99,441` orders) | **Conditional (Verify in Phase 2)** | Low apparent repeat delta (`3,345` extra orders gross); RFM/cohorts may be sparse; no confirmed churn |
| **Product Analytics** | Item prices, products, translations, reviews | `order_items`, `products`, `translation`, `reviews` | **Supported** *(Basket conditional)* | No product names/brands; 610 null categories & 2 unmapped categories; basket signal unverified |
| **Regional Analytics** | Customer/seller state, city, zip, coordinates | `customers`, `sellers`, `geolocation` | **Supported** | Raw geolocation noisy/duplicated; 23 seller states vs. 27 customer states |
| **Seller Analytics** | `seller_id`, prices, freight, limits, reviews | `order_items`, `sellers`, `orders`, `reviews` | **Supported** | Outlier `shipping_limit_date` in `2020` needs inspection |
| **Delivery Analytics** | Purchase, approval, carrier, actual & estimated dates, reviews | `orders`, `order_reviews` | **Supported** | Delay–review link is correlational, not causal; review comments out of core scope |
| **Forecasting** | Long, continuous, clean periodic time series | `orders`, `order_items` (`2016–2018` purchase window) | **Conditional (Optional — Phase 9)** | ~25 months total span with likely sparse start/end months; verify continuous seasonality in Phase 2 |

---

## I. Files Created or Modified

| File | Action | Purpose |
|---|---|---|
| `.gitignore` | Created | Excludes raw CSVs, ZIPs, secrets, caches, venvs, IDE files, logs |
| `README.md` | Created | Minimal Phase 1 project overview, stack, source, status & acquisition steps |
| `scripts/verify_raw_data.py` | Created | Reusable read-only verifier for file integrity, SHA-256, encodings, schemas & dates |
| `docs/DATASET_MANIFEST.csv` | Created | Verifiable manifest of all 9 raw files with sizes, shapes & SHA-256 checksums |
| `docs/DATA_SOURCE.md` | Created | Official source provenance, version, licensing, instructions & known limitations |
| `docs/DATA_DICTIONARY.md` | Created | Preliminary raw-layer data dictionary & conceptual source relationship diagram |
| `reports/PHASE_1_REPORT.md` | Created | Complete Phase 1 execution & verification report |
| `data/raw/*.csv` (9 files) | Acquired (untouched) | Official immutable Olist dataset CSVs |

*(No existing files outside `CommerceIQ/` were modified or deleted.)*

---

## J. Issues and Risks

1. **Power BI Desktop not installed:** Will block **Phase 8** until manually installed (does not block Phases 2–7).
2. **`psycopg2` / `sqlalchemy` not yet installed:** Required prior to **Phase 5** PostgreSQL ETL development.
3. **`shipping_limit_date` outlier in `2020`:** Needs row-level inspection in Phase 2 before building seller-dispatch SLAs.
4. **2 unmapped product categories (`73` vs. `71`) & `610` null categories:** Requires explicit mapping/fallback strategy in Phase 3.
5. **UTF-8 BOM in `product_category_name_translation.csv`:** Must read with `utf-8-sig` during Phase 3–5 ETL so column name has no hidden `\ufeff`.
6. **Non-unique `review_id` and `order_id` in reviews:** Must decide exact `fact_reviews` grain and deduplication/aggregation policy after Phase 2 inspection.
7. **Unmatched order counts across child tables:** `99,441` orders vs. `99,440` with payments, `98,673` with reviews, and `98,666` with items — investigate by `order_status` in Phase 2.
8. **Low gross repeat-order delta (`99,441 − 96,096 = 3,345`):** Confirms strong suspicion of low repeat-purchase rate; exact delivered repeat rate and RFM/cohort viability will be measured in Phase 2.
9. **Zip-code leading zeros & geolocation duplication (`261,831` exact duplicates):** Require string zero-padding and aggregation to 1 row per prefix in Phase 3.
10. **Changes vs. Phase 0:** Verified Kaggle API `currentVersionNumber: 2` (`2021-10-01`) vs. historical "Version 6" mention in description; confirmed `PostgreSQL 18.6` is already installed and running; confirmed `shipping_limit_date` reaches `2020`; confirmed `(review_id, order_id)` composite key is unique across all `99,224` rows.

---

## K. Recommendations for Phase 2 (Data Profiling & EDA)

1. **Order-status breakdown & cross-table orphan audit:** Quantify the `775` orders without items, `1` order without payments, `768` orders without reviews, and null timestamps grouped by `order_status`.
2. **Temporal completeness audit:** Inspect monthly order counts (`2016-09` through `2018-10`) to identify exact incomplete ramp-up, gap, and tail months—and verify valid YoY and forecasting windows.
3. **Chronological & outlier anomalies:** Investigate `shipping_limit_date` in `2020`, inverted timestamps, `price`/`freight_value`/`payment_value` distributions, `payment_type` values, and Brazilian lat/lng bounds.
4. **Customer & repeat-purchase profiling:** Compute exact delivered-order repeat-purchase rate, check whether any `customer_unique_id` changes zip/city/state across orders (to finalize `dim_customers` grain in Phase 4!), and assess RFM & cohort signal strength.
5. **Product & basket profiling:** Identify the 2 unmapped Portuguese categories, inspect the `610` null-category products, and measure the share of orders with ≥2 distinct `product_id`s/categories to decide whether Basket Analysis is worthwhile.
6. **Payment vs. item reconciliation:** Quantify differences between `SUM(payment_value)` and `SUM(price + freight_value)` per `order_id`.
7. **Review key & coverage profiling:** Inspect duplicate `review_id` and multi-review `order_id` cases to finalize `fact_reviews` modeling rules.
8. **Geolocation profiling:** Quantify unmatched zip prefixes between `customers`/`sellers` and `geolocation`, out-of-Brazil coordinates, and city-name spelling variants.

---

## L. Final Phase Status

**PHASE 1 COMPLETED — READY FOR PHASE 2**
