# CommerceIQ — Power BI Semantic Model Specification

## 1. Architecture Decision: Multi-Fact Constellation Star Schema

Instead of importing `analytics.v_order_summary` as a single wide flat table (which hides item/product/seller/payment-method/review-score detail and invites duplicate sums), CommerceIQ uses **four grain-separated fact tables** surrounded by **six conformed dimensions** plus **two small snapshot tables** for fixed-period diagnostics (cohort retention and category YoY growth).

### Why NOT `analytics.v_order_summary` as Primary Fact?
- `v_order_summary` pre-aggregates items, payments, and reviews to `order_id` (`99,441` rows) — excellent for SQL reconciliation, **but** it cannot slice by `product_id`, `category_english`, `seller_id`, `payment_type`, `payment_installments`, or individual `review_score` (`1..5`).
- Importing **both** `v_order_summary` and `FactOrders` would duplicate the same order grain (`99,441` rows) and waste RAM.
- Instead, we import the lean BI views in [`database/powerbi/02_create_bi_views.sql`](../database/powerbi/02_create_bi_views.sql), which inherit **verified historical order-time `order_state` and `order_macro_region`** safely via many-to-one joins to `dw.fact_orders`.

---

## 2. Imported Tables & Views (Import Mode — PostgreSQL `127.0.0.1:5432/commerceiq`)

### A. Conformed Dimensions

| Power BI Table | PostgreSQL Source | Grain / Primary Key | Expected Rows | Required Columns | Excluded Columns |
|---|---|---|---:|---|---|
| `DimDate` | `dw.dim_date` | 1 row / `date_key` | 852 | All 15 cols (`date_key`..`is_yoy_comparable_month`) | None (`2016-09-01`–`2018-12-31`; mark as Date Table on `date_key`) |
| `DimOrderStatus` | `dw.dim_order_status` | 1 row / `order_status` | 8 | All 7 cols | None |
| `DimOrderGeo` | `analytics.v_bi_dim_order_geo` | 1 row / `order_state` | 27 | `order_state`, `order_macro_region`, `state_name`, `country_name`, `state_lat`, `state_lng` | None (pure historical order-time geography!) |
| `DimCustomer` | `analytics.v_bi_dim_customer` | 1 row / `customer_unique_id` | 96,096 | All 20 cols (incl. fixed `2018-10-18` RFM snapshot) | None (`latest_*` clearly labeled as *latest observed*, never used for regional sales!) |
| `DimProduct` | `dw.dim_products` | 1 row / `product_id` | 32,951 | `product_id`, `category_english`, `product_category_name`, `translation_source`, `is_category_missing_raw`, `product_weight_g`, `product_photos_qty` | Raw length/height/width/name/desc lengths (keep model lean) |
| `DimSeller` | `dw.dim_sellers` | 1 row / `seller_id` | 3,095 | `seller_id`, `seller_zip_code_prefix`, `seller_city`, `seller_state`, `seller_macro_region`, `has_geo_lookup_match` | None (seller geography stays **separate** from customer `DimOrderGeo`!) |

### B. Grain-Separated Fact Tables

| Power BI Table | PostgreSQL Source | Grain / Primary Key | Expected Rows | Key Foreign Keys | Excluded Columns |
|---|---|---|---:|---|---|
| `FactOrders` | `analytics.v_bi_fact_orders` | 1 row / `order_id` | 99,441 | `customer_unique_id`, `order_status`, `order_state`, `purchase_date_key` (active), `delivered_date_key` (inactive) | Raw timestamps, `order_city` (low-use high-cardinality), redundant anomaly flags |
| `FactOrderItems` | `analytics.v_bi_fact_order_items` | 1 row / `(order_id, order_item_id)` | 112,650 | `product_id`, `seller_id`, `customer_unique_id`, `order_status`, `order_state`, `purchase_date_key` | `shipping_limit_date` (avoid 2020 calendar break!), `shipping_limit_gap_days` |
| `FactPayments` | `analytics.v_bi_fact_payments` | 1 row / `(order_id, payment_sequential)` | 103,886 | `customer_unique_id`, `order_status`, `order_state`, `purchase_date_key` (**NO product/seller FK!**) | `is_zero_installments`, `is_undefined_payment_type` |
| `FactReviews` | `analytics.v_bi_fact_reviews` | 1 row / `(review_id, order_id)` | 99,224 | `customer_unique_id`, `order_status`, `order_state`, `purchase_date_key` (active), `review_creation_date_key` (inactive) (**NO product/seller FK!**) | All free-text comments (`staging.reviews` never imported!), answer timestamp |

### C. Disconnected Fixed-Snapshot & Helper Tables *(Page 3, 4 & 6)*

| Power BI Table | PostgreSQL / Model Source | Expected Rows | Purpose & Filter Rule |
|---|---|---:|---|
| `DimCategory` | Model helper table (`DimCategory[Category]`) — *see Section 3.1 below* | `74` *(expected)* | **15th model table** inside `CommerceIQ_Final.pbix` — provides a unified `Product Category` dropdown slicer on Page 4. |
| `CohortRetentionSnapshot` | `analytics.v_customer_cohort_retention` | 190 | Fixed `2017-02`–`2018-08` cohort matrix (`0` right-censored future cells). **Unrelated** so date slicers cannot distort cohort math! |
| `CategoryGrowthSnapshot` | `analytics.v_category_growth` | 73 | Fixed `Feb–Aug 2017 vs. 2018` YoY table (tiny `<R$1k` baselines suppressed). |
| `SellerScorecardSnapshot` | `analytics.v_seller_scorecard` | 2,970 | Single-seller SLA/review scorecard (`meets_min_sla_sample_30`). **Unrelated** (or page-scoped) so product slicers cannot imply order-level SLA attribution! |
| `_Measures` | Blank entered table (`Enter Data`) | 0 (1 hidden col) | Holds all **51 audited DAX measures** in 5 display folders (incl. `Category Cumulative GMV %`). |

#### 3.1 `DimCategory` Helper Table Architecture Note
- **Observed Purpose (verified from `CommerceIQ_Final.pbix`):** Present as node #15 in `DiagramLayout` and bound to Page 4's `Product Category` dropdown slicer (`DimCategory[Category]`), while Page 4's Pareto combo chart reads `DimProduct[category_english]` and Page 4's YoY scatter/bar/table visuals read `CategoryGrowthSnapshot`.
- **Creation Method & Relationship Direction (Verification Boundary):** Because Power BI Desktop stores Power Query M expressions, DAX calculated-table definitions, and relationship edges inside the **VertiPaq-compressed binary `DataModel`**, those internal definitions cannot be inspected programmatically without opening Power BI Desktop / TOM. Accordingly:
  - **Intended / Expected Design:** Unique distinct English category list (`74` rows), acting as a **one-to-many (`1:*`), single-direction** filter table flowing `DimCategory[Category]` → `DimProduct[category_english]` (and optionally `CategoryGrowthSnapshot[category_english]`), with **zero bidirectional** and **zero fact-to-fact** relationships.
  - **Audit Action:** Confirm the exact creation method (e.g., DAX `DISTINCT(VALUES('DimProduct'[category_english]))` or Power Query distinct category list) and relationship arrows inside Power BI Desktop **Model view** whenever republishing the `.pbix`.

> **Explicitly Excluded from Import:** `staging.*` (all 10 tables, esp. `738,332` raw geolocation rows & review text), `dw.dim_geography` (`19,177` rows — unneeded for state-level Brazil maps; saves RAM), `analytics.v_order_summary` (avoid duplicate order grain), and `analytics.v_delivery_review_pairs`.

---

## 3. Relationship Matrix (Zero Bidirectional, Zero Fact-to-Fact!)

| From (Many) | Column | To (One) | Column | Cardinality | Cross-Filter | Active? |
|---|---|---|---|---|---|---|
| `FactOrders` | `purchase_date_key` | `DimDate` | `date_key` | `*:1` | Single | **Yes** |
| `FactOrders` | `delivered_date_key` | `DimDate` | `date_key` | `*:1` | Single | No *(use `USERELATIONSHIP`)* |
| `FactOrders` | `order_status` | `DimOrderStatus` | `order_status` | `*:1` | Single | **Yes** |
| `FactOrders` | `order_state` | `DimOrderGeo` | `order_state` | `*:1` | Single | **Yes** |
| `FactOrders` | `customer_unique_id` | `DimCustomer` | `customer_unique_id` | `*:1` | Single | **Yes** |
| `FactOrderItems` | `purchase_date_key` | `DimDate` | `date_key` | `*:1` | Single | **Yes** |
| `FactOrderItems` | `order_status` | `DimOrderStatus` | `order_status` | `*:1` | Single | **Yes** |
| `FactOrderItems` | `order_state` | `DimOrderGeo` | `order_state` | `*:1` | Single | **Yes** |
| `FactOrderItems` | `customer_unique_id` | `DimCustomer` | `customer_unique_id` | `*:1` | Single | **Yes** |
| `FactOrderItems` | `product_id` | `DimProduct` | `product_id` | `*:1` | Single | **Yes** |
| `FactOrderItems` | `seller_id` | `DimSeller` | `seller_id` | `*:1` | Single | **Yes** |
| `FactPayments` | `purchase_date_key` | `DimDate` | `date_key` | `*:1` | Single | **Yes** |
| `FactPayments` | `order_status` | `DimOrderStatus` | `order_status` | `*:1` | Single | **Yes** |
| `FactPayments` | `order_state` | `DimOrderGeo` | `order_state` | `*:1` | Single | **Yes** |
| `FactPayments` | `customer_unique_id` | `DimCustomer` | `customer_unique_id` | `*:1` | Single | **Yes** |
| `FactReviews` | `purchase_date_key` | `DimDate` | `date_key` | `*:1` | Single | **Yes** |
| `FactReviews` | `review_creation_date_key` | `DimDate` | `date_key` | `*:1` | Single | No *(use `USERELATIONSHIP`)* |
| `FactReviews` | `order_status` | `DimOrderStatus` | `order_status` | `*:1` | Single | **Yes** |
| `FactReviews` | `order_state` | `DimOrderGeo` | `order_state` | `*:1` | Single | **Yes** |
| `FactReviews` | `customer_unique_id` | `DimCustomer` | `customer_unique_id` | `*:1` | Single | **Yes** |

**Baseline Core Relationships:** **`18` active** | **`2` inactive** | **`0` bidirectional** | **`0` fact-to-fact**.  
*(`CommerceIQ_Final.pbix` also includes model table **`DimCategory`** — 15 tables total in `DiagramLayout` — bound to Page 4's `Product Category` slicer. Because `DataModel` is VertiPaq-compressed binary, confirm its exact relationship arrow(s) and single-direction setting directly inside Power BI Desktop Model view.)*

---

## 4. Key Governance Rules
1. **Historical Geography:** Every Region/State slicer filters `DimOrderGeo` (`order_state` at purchase time). Seller location lives exclusively on `DimSeller` (`seller_state`).
2. **Product & Seller Scope:** Filtering `DimProduct` or `DimSeller` filters **`FactOrderItems` ONLY** — never `FactOrders`, `FactPayments`, or `FactReviews`. Use `Delivered Orders (From Items)` for product/category/seller pages and **disable interactions** from Category/Seller slicers to payment/order-level cards!
3. **Fixed Customer Segments:** `DimCustomer[customer_segment_snapshot]` is computed as of **`2018-10-18`**. Always label Page 3 visuals *"Fixed Historical Snapshot (as of 2018-10-18)"*.
4. **SLA Consistency:** All primary late-delivery visuals use **calendar-date SLA** (`FactOrders[is_late_delivery]`: `6,534` late, `2.2718` order-weighted mean review score). Exact-timestamp SLA (`is_late_delivery_exact_ts`) is retained solely for audit documentation.
