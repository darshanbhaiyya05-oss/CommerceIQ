# CommerceIQ — Page Layout & Interactivity Specifications (6 Pages)

**Canvas:** Widescreen `16:9` (`1280 × 720 px`), Theme: [`commerceiq_theme.json`](commerceiq_theme.json)  
**Top Navigation Bar (`y = 0..52 px`):** Dark Navy `#0F2942` bar with **CommerceIQ** wordmark (left), 6 page-navigation pill buttons (center), **Reset Filters** bookmark button (right).  
**Slicer Rail (`y = 58..108 px`):** Horizontal clean dropdown slicers with `#FFFFFF` fill and `#E2E8F0` border.

---

## Page 1 — Executive Overview
- **Business Objective:** Single-screen executive pulse of marketplace health.
- **Slicers (Synced with Pages 2, 5):** `DimDate[year_month]` (range/dropdown), `DimOrderGeo[order_macro_region]`, `DimOrderGeo[order_state]`.
- **KPI Card Strip (`y = 116..204 px`, 6 equal cards):**
  1. `[Merchandise GMV]` (`R$13.22M`)
  2. `[Delivered Orders]` (`96,478`)
  3. `[Delivered Unique Customers]` (`93,358`)
  4. `[Average Order Value (AOV)]` (`R$137.04`, subtitle: *excl. freight*)
  5. `[Order Completion Rate]` (`97.02%`)
  6. `[Avg Review Score (Order-Weighted)]` (`4.087`)
- **Visual Grid:**
  - *Left-Top (`640×240`):* **Line & Clustered Column Chart** — Monthly Merchandise GMV & Delivered Orders (`DimDate[year_month]` × `[Merchandise GMV]` / `[Delivered Orders]`). Filter: `is_complete_reporting_month = TRUE` *(or shade boundary months via subtitle note)*.
  - *Right-Top (`600×240`):* **Clustered Bar Chart** — Top 10 Categories by `[Merchandise GMV]` (`DimProduct[category_english]`).
  - *Left-Bottom (`420×230`):* **Donut Chart** — Order Status Distribution (`DimOrderStatus[status_group]` / `order_status` × `[Total Orders]`).
  - *Center-Bottom (`420×230`):* **Clustered Bar Chart** — GMV by Macro-Region (`DimOrderGeo[order_macro_region]` × `[Merchandise GMV]`).
  - *Right-Bottom (`390×230`):* **Executive Summary Text Box** — 4 key verified takeaways (`93.23%` on-time, `3.00%` repeat, top 18 categories = `80%` GMV, BRL native currency).

## Page 2 — Sales, Growth & Payments
- **Business Objective:** Momentum, seasonality, comparable YoY growth, and payment mix.
- **Slicers:** `DimDate[year_num]`, `DimDate[is_complete_reporting_month]` (default `TRUE`), `DimOrderGeo[order_macro_region]`.
- **KPI Cards (5 cards):** `[Merchandise GMV]`, `[Gross Order Value (Delivered)]`, `[Recorded Payment Value (Delivered)]` *(subtitle: "NOT net settled revenue")*, `[MoM Growth %]`, `[YoY Growth %]`.
- **Visual Grid:**
  - *Left-Top:* **Line Chart** — Monthly GMV vs. `[Rolling 3M GMV]` (`DimDate[year_month]`, complete window only).
  - *Right-Top:* **Clustered Column Chart** — Comparable YoY `Feb–Aug 2017 vs. 2018` (`DimDate[month_short]` × `[Merchandise GMV]`, Legend: `DimDate[year_num]`, Filter: `is_yoy_comparable_month = TRUE`).
  - *Left-Bottom:* **Clustered Bar Chart** — Recorded Payments by `FactPayments[payment_type]` (`credit_card`, `boleto`, `voucher`, `debit_card`).
  - *Right-Bottom:* **Column Chart** — Installment Distribution (`FactPayments[payment_installments]` × `[Recorded Payment Value (Delivered)]`).

## Page 3 — Customer & Retention Analytics
- **Business Objective:** Buyer concentration, modified RFM segments, and cohort retention reality.
- **Subheader Banner (Amber `#FEF3C7` pill):** *"Fixed Historical Snapshot (as of 2018-10-18). Date slicers do not dynamically recalculate segments or cohorts. No churn or future CLV labels."*
- **Slicers (Page-only — NOT synced!):** `DimCustomer[customer_segment_snapshot]` (exclude `No Delivered Order`), `DimCustomer[latest_macro_region]`.
- **KPI Cards (4 cards):** `[Delivered Customers (Snapshot)]` (`93,358`), `[Delivered Repeat Customers (Snapshot)]` (`2,801`), `[Repeat Purchase Rate (Order-ID)]` (`3.00%`), `[Observed Avg Customer Spend]` (`R$141.62`).
- **Visual Grid:**
  - *Left-Top:* **Clustered Bar Chart** — Customer Count by `customer_segment_snapshot`.
  - *Center-Top:* **Clustered Bar Chart** — GMV Share % by `customer_segment_snapshot` (`[Customer Segment GMV Share %]`).
  - *Right-Top:* **Table / Callout** — Repeat Definition Comparison: Order-ID (`2,801` / `3.00%`) vs. Distinct Day (`2,015` / `2.16%`), `786` same-day-only repeat buyers, median gap `29.46 d`.
  - *Bottom-Left (`820×270`):* **Matrix Heatmap** — `CohortRetentionSnapshot` (`cohort_year_month` rows × `months_since_first_purchase` cols × `retention_pct` values). Conditional background color (`#F1F5F9` → `#0D9488`). **Right-censored cells remain BLANK, never `0%`!**
  - *Bottom-Right (`410×270`):* **Clustered Column** — Single-Order (`R$137.96`) vs. Repeat (`R$260.05`) Avg Observed Spend.

## Page 4 — Product & Category Performance
- **Business Objective:** Catalog Pareto concentration, category growth matrix, and freight burden.
- **Slicers (Page-only for Category):** `DimProduct[category_english]`, `DimDate[year_month]`, `DimOrderGeo[order_macro_region]`.
- **Interaction Guard:** Disable Category slicer interactions to any payment/order-level cards (only `[Merchandise GMV]`, `[Products Sold]`, `[Categories Active]`, `[Delivered Orders (From Items)]`).
- **KPI Cards (4 cards):** `[Merchandise GMV]`, `[Products Sold (Delivered)]`, `[Categories Active (Delivered)]`, `[Delivered Orders (From Items)]`.
- **Visual Grid:**
  - *Left-Top:* **Combo Chart (Pareto)** — Top 20 Categories `[Merchandise GMV]` + cumulative % line *(subtitle: "18 of 74 categories drive 80% of GMV")*.
  - *Right-Top:* **Scatter Plot (Opportunity Matrix)** — `CategoryGrowthSnapshot` (`gmv_2018_brl` X-axis × `gmv_yoy_growth_pct` Y-axis, Bubble size = `gmv_yoy_delta_brl`, Filter: `is_tiny_2017_baseline = FALSE`).
  - *Left-Bottom:* **Clustered Bar Chart** — Top 10 Categories by Absolute YoY BRL Growth (`CategoryGrowthSnapshot[gmv_yoy_delta_brl]`).
  - *Right-Bottom:* **Table** — Category Scorecard (`category_english`, `gmv_2018_brl`, `gmv_yoy_delta_brl`, `gmv_yoy_growth_pct`, `freight_burden_2018_pct`).

## Page 5 — Regional & Market Analytics
- **Business Objective:** Demand, freight burden, SLA speed, and seller density by historical customer geography.
- **Slicers (Synced with Page 1):** `DimDate[year_month]`, `DimOrderGeo[order_macro_region]`, `DimOrderGeo[order_state]`.
- **KPI Cards (5 cards):** `[Merchandise GMV]`, `[Delivered Orders]`, `[Delivered Unique Customers]`, `[Average Order Value (AOV)]`, `[Late Delivery Rate]`.
- **Visual Grid:**
  - *Left (`580×490`):* **Azure/Bubble Map** (fallback: **Ranked State Bar Chart** if map tiles offline) — `DimOrderGeo[state_name]` + `state_lat`/`state_lng`, Bubble size = `[Merchandise GMV]`, Color saturation = `[Late Delivery Rate]`.
  - *Right-Top:* **Clustered Bar Chart** — Top 12 States by `[Merchandise GMV]`.
  - *Right-Middle:* **Clustered Bar Chart** — Regional `[Freight-to-GMV %]` vs. `[Late Delivery Rate]` (`DimOrderGeo[order_macro_region]`).
  - *Right-Bottom:* **Table** — Region Diagnostics (`delivered_orders`, `delivered_gmv_brl`, `freight_to_gmv_pct`, `late_delivery_rate_pct`, `avg_delivery_days`, `seller_count`, `gmv_yoy_growth_pct`).

## Page 6 — Seller & Operational Performance
- **Business Objective:** Seller concentration, SLA reliability, and delivery-satisfaction association.
- **Subtitle Banner:** *"Seller SLA & review metrics restrict strictly to single-seller orders (n ≥ 30 threshold). Statistical framing: Delivery delays are associated with lower customer satisfaction (not proven causation)."*
- **Slicers:** `DimSeller[seller_macro_region]`, `SellerScorecardSnapshot[meets_min_sla_sample_30]` (default `TRUE` on SLA table), `DimDate[year_month]`.
- **KPI Cards (6 cards):** `[Active Sellers (Delivered)]`, `[SLA-Eligible Orders]`, `[On-Time Delivery Rate]`, `[Late Delivery Rate]`, `[Average Delivery Duration (Days)]`, `[Avg Review Score (Order-Weighted)]`.
- **Visual Grid:**
  - *Left-Top:* **Clustered Column Chart** — On-Time (`4.291`) vs. Late (`2.272`) Avg Review Score (`FactReviews[is_late_delivery]` × `[Avg Review Score (Order-Weighted)]`, `is_eligible_for_delivery_kpi = TRUE`).
  - *Center-Top:* **100% Stacked Bar Chart** — Review Score Mix (1–5★) for On-Time vs. Late *(highlights `53.69%` pure 1-star late vs. `6.58%` on-time!)*.
  - *Right-Top:* **Callout Box** — Non-Parametric Stats: Spearman `ρ = -0.1762`, rank-biserial `r = 0.638`, mean diff `2.0188` (95% bootstrap CI `[1.98, 2.06]`), `p < 0.001`.
  - *Bottom-Left:* **Clustered Bar Chart** — Top 15 Sellers by `delivered_gmv_brl` (`SellerScorecardSnapshot`).
  - *Bottom-Right:* **Interactive Table** — Seller Scorecard (`gmv_rank`, `seller_state`, `delivered_gmv_brl`, `distinct_delivered_orders`, `single_seller_late_rate_pct`, `single_seller_avg_delivery_days`, `single_seller_avg_review_score`; conditional coral highlight when `late > 10%`).

---

## Interactivity & Slicer Sync Matrix
| Slicer | Synced Pages | Disabled Interactions |
|---|---|---|
| `DimDate[year_month]` | 1, 2, 5, 6 | Does NOT filter `CohortRetentionSnapshot`, `CategoryGrowthSnapshot`, or `DimCustomer` RFM snapshot |
| `DimOrderGeo[order_macro_region / order_state]` | 1, 2, 5 | Does NOT filter `CohortRetentionSnapshot` or `SellerScorecardSnapshot` |
| `DimProduct[category_english]` | Page 4 only | Disabled on order-level/payment cards |
| `DimSeller[seller_macro_region]` | Page 6 only | Disabled on `FactOrders` / `FactPayments` / `FactReviews` global cards |
| Reset Filters Button | All 6 pages | Bookmark clearing all slicers back to default unfiltered state |
