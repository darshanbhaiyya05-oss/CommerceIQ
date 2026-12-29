# Data Source Documentation — CommerceIQ

## 1. Official Source Overview

| Field | Verified Value |
|---|---|
| **Dataset Name** | Brazilian E-Commerce Public Dataset by Olist |
| **Publisher / Owner** | Olist (`olistbr`) |
| **Creator** | Francisco Magioli |
| **Official URL** | https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce |
| **Kaggle Dataset ID** | `55151` |
| **Current Kaggle Version** | Version `2` *(see note below regarding description text)* |
| **Last Updated (Kaggle API)** | `2021-10-01T19:08:27.97Z` |
| **Total Uncompressed Size** | `126,186,995` bytes (`120.34 MiB`) across 9 CSV files |
| **Downloaded Archive Size** | `44,717,580` bytes (`42.65 MiB`) ZIP |
| **Kaggle Usability Rating** | `1.0` |
| **Acquisition Date** | `2026-12-24` |
| **Acquisition Method** | Official Kaggle public API v1 download endpoint (`https://www.kaggle.com/api/v1/datasets/download/olistbr/brazilian-ecommerce`), extracted to `data/raw/` |

> **Version Note:** Kaggle's API reports `currentVersionNumber: 2` (`lastUpdated: 2021-10-01`). The dataset description mentions a historical *"Version 6"* removal of a separate classified dataset; this reflects Olist's earlier release history prior to the current Kaggle version numbering.

## 2. Dataset Description & Context

The dataset contains anonymized real commercial records of approximately 100,000 orders placed on the **Olist Store** platform in Brazil across multiple marketplaces. Olist connects small and medium businesses to major sales channels under a single contract; sellers fulfill orders directly to buyers through Olist logistics partners, and customers receive post-delivery (or post-estimated-delivery) satisfaction surveys by email.

According to Olist's official description:
- An order may contain multiple items.
- Each item in an order may be fulfilled by a distinct seller.
- Text references to stores and partners in review comments were anonymized using names of *Game of Thrones* great houses.
- Monetary values are recorded in native **Brazilian Real (BRL)** (consistent with Brazilian commercial records; Phase 2 will sanity-check distributions and value ranges).

## 3. Documented vs. Observed Historical Coverage

- **Documented period (Kaggle description):** 2016 to 2018.
- **Verified observed timestamps in raw files:**
  - `order_purchase_timestamp`: `2016-09-04 21:15:19` to `2018-10-17 17:30:18` (years `2016`, `2017`, `2018`)
  - `order_approved_at`: `2016-09-15 12:16:38` to `2018-09-03 17:40:06`
  - `order_delivered_carrier_date`: `2016-10-08 10:34:01` to `2018-09-11 19:48:28`
  - `order_delivered_customer_date`: `2016-10-11 13:46:32` to `2018-10-17 13:22:46`
  - `order_estimated_delivery_date`: `2016-09-30 00:00:00` to `2018-11-12 00:00:00`
  - `review_creation_date`: `2016-10-02 00:00:00` to `2018-08-31 00:00:00`
  - `review_answer_timestamp`: `2016-10-07 18:32:28` to `2018-10-29 12:27:35`
  - `shipping_limit_date`: `2016-09-19 00:15:34` to `2020-04-09 22:35:08` *(outlier year `2020` flagged for Phase 2 inspection)*

Detailed monthly completeness, ramp-up/drop-off windows, and gap analysis are deferred to **Phase 2**.

## 4. Licensing & Attribution Requirements

- **License:** **CC BY-NC-SA 4.0** — Creative Commons Attribution–NonCommercial–ShareAlike 4.0 International.
- **Portfolio & Educational Usage:** Permitted for non-commercial portfolio, educational, and analytical projects.
- **Attribution Required:** Credit **Olist** and the official Kaggle dataset (`https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce`) in documentation, reports, dashboards, and repository README.
- **Non-Commercial & ShareAlike:** Cannot be used directly for commercial resale/products; any publicly redistributed *adapted/derived* copies of the dataset itself must carry compatible CC BY-NC-SA 4.0 terms.
- **Redistribution Practice:** Raw CSV files are **not committed to GitHub**. Users reproduce `data/raw/` directly from Kaggle.

## 5. Manual & Automated Download Instructions

### Option A — Browser Download (Kaggle)
1. Visit https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce.
2. Click **Download** to download the official ZIP archive (sign in if prompted by Kaggle).
3. Extract all 9 CSV files into `CommerceIQ/data/raw/` preserving original filenames.

### Option B — Official Kaggle API / CLI
- If you configure Kaggle CLI locally (`~/.kaggle/kaggle.json`—never commit or share credentials), run:
  ```powershell
  kaggle datasets download -d olistbr/brazilian-ecommerce -p data/raw --unzip
  ```
- Verify integrity afterwards:
  ```powershell
  python scripts/verify_raw_data.py
  ```

## 6. Known Limitations & Phase 1 Observations

- **No cost/margin/marketing/funnel data:** Excludes COGS, net profit, CAC, ad spend, website sessions, clicks, and cart abandonment.
- **No human-readable product names:** Products are identified by hashed `product_id`, category name, photo count, text length, and physical dimensions.
- **Order-specific vs. persistent customer IDs:** `customer_id` is unique per order (`99,441`); `customer_unique_id` identifies persistent shoppers (`96,096`).
- **Fixed historical window:** Dataset ends in late 2018; inactivity cannot be treated as confirmed customer churn, and spending cannot be treated as true future CLV.
- **Portuguese text & category names:** Reviews and raw category names are in Portuguese; text-based review NLP is out of core scope.
- **Unmapped category gap:** `olist_products_dataset.csv` has `73` distinct non-null categories vs. `71` rows in `product_category_name_translation.csv` (2 categories to verify in Phase 2).
- **Encoding & header quirks:** `product_category_name_translation.csv` includes a UTF-8 BOM (`utf-8-sig`); `olist_products_dataset.csv` contains misspelled raw columns (`product_name_lenght`, `product_description_lenght`).
- **Raw data noise:** `olist_geolocation_dataset.csv` contains `261,831` exact duplicate rows and many coordinate records per zip-code prefix.
- **Unmatched order counts across child tables:** Not every order in `olist_orders_dataset.csv` (`99,441`) has rows in `order_items` (`98,666`), `payments` (`99,440`), or `reviews` (`98,673`).
- **Non-unique `review_id` and `order_id` in reviews:** Composite `(review_id, order_id)` is unique (`99,224` rows), but neither single column is unique alone.
- **Outlier `shipping_limit_date`:** Extends into `2020`, beyond the `2016–2018` order purchase window.
- **Zip-code leading zeros:** Raw integer inference strips leading zeros from 5-digit Brazilian zip-code prefixes (CEP); standardize as 5-character strings in Phase 3.
- **Optional supplementary datasets:** Olist also publishes a *Marketing Funnel Dataset*, which is **not** downloaded or included in Phase 1 (out of current scope unless separately approved).

## 7. Raw Data Storage Policy

- All files in `data/raw/` are **immutable**.
- Do not edit, clean, deduplicate, rename, impute, or overwrite any file inside `data/raw/`.
- Integrity is tracked via SHA-256 checksums in [`docs/DATASET_MANIFEST.csv`](DATASET_MANIFEST.csv).
- `data/raw/` and `*.zip` archives are excluded via `.gitignore`.
