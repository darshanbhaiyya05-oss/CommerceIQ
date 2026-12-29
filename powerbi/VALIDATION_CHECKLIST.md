# CommerceIQ — Phase 8 Validation & QA Checklist

Complete every check inside Power BI Desktop before marking Phase 8 **`COMPLETED`**.

## 1. Environment & Connectivity
- [ ] Power BI Desktop installed and opens `CommerceIQ.pbip` (or `.pbix`) cleanly.
- [ ] `database/powerbi/02_create_bi_views.sql` deployed to `commerceiq` with `0` errors.
- [ ] Import mode refreshes cleanly using Database auth (zero hardcoded credentials in M/PBIP).
- [ ] **Auto date/time** disabled.

## 2. Semantic Model Integrity
- [ ] Exact row counts verified (`DimDate` 852, `DimOrderStatus` 8, `DimOrderGeo` 27, `DimCustomer` 96,096, `DimProduct` 32,951, `DimSeller` 3,095, `FactOrders` 99,441, `FactOrderItems` 112,650, `FactPayments` 103,886, `FactReviews` 99,224).
- [ ] `18` active + `2` inactive single-direction `*:1` relationships; `0` bidirectional; `0` fact-to-fact.
- [ ] Snapshot tables (`CohortRetentionSnapshot`, `CategoryGrowthSnapshot`, `SellerScorecardSnapshot`) are disconnected.
- [ ] `DimOrderGeo` preserves historical `order_state` (seller geo kept separate in `DimSeller`).

## 3. Unfiltered SQL ↔ DAX Reconciliation
- [ ] All 16 unfiltered KPIs match [`reports/phase_8/SQL_DAX_RECONCILIATION.csv`](../reports/phase_8/SQL_DAX_RECONCILIATION.csv) to `0.00` (or documented rounding).
- [ ] `No Delivered Order` excluded from delivered customer segment cards (`93,358` buyers, `R$13,221,498.11`).
- [ ] Incomplete months return `BLANK()` (not `0%`) for MoM and YoY growth.

## 4. Filtered Scenario Checks
- [ ] Month **`2018-05`**: `6,873` total / `6,749` delivered / `R$977,544.69` GMV / `R$144.84` AOV / `443` late.
- [ ] Category **`health_beauty`**: `R$1,233,131.72` GMV / `8,647` delivered orders (from items) / `9.33%` share.
- [ ] State **`SP`**: `41,746` total / `40,501` delivered / `R$5,067,633.16` GMV / `4.49%` late.
- [ ] Segment **`Repeat High-Spend`**: `952` customers / `R$476,596.76` GMV (`3.60%` share).
- [ ] Seller **`4869f7a5dfa277a7dca6462dcf3b52b2`**: `R$226,987.93` GMV / `1,124` delivered orders / `1.72%` share.

## 5. Presentation, Ethics & Interactivity
- [ ] All 6 pages navigable, Reset Filters bookmark works, slicer sync respects boundaries.
- [ ] Category/Seller slicers do NOT mislead global order/payment cards.
- [ ] Cohort heatmap leaves right-censored cells **blank** (never `0%`).
- [ ] Zero churn, true CLV, profit, margin, CAC, ROI, or literal `p = 0.0` labels anywhere.
- [ ] Delivery-satisfaction caption states *"associated with lower customer satisfaction"* (not causation).
- [ ] All 6 screenshots saved in `powerbi/screenshots/`.
