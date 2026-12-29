# CommerceIQ — Phase 8.2 DAX Audit & TMDL Generation Report

**Date:** `2026-12-28`  
**Project Root:** `<PROJECT_ROOT>`  
**Status:** **STATIC AUDIT COMPLETE — LIVE POWER BI TMDL IMPORT & EXECUTION PENDING**

> **Verification Boundary:** All checks performed here are **static** (DAX syntax, table/column cross-check, dependency DAG, cycle detection, TMDL tab/block structure, and SQL parity verified against validated staging CSVs and live Phase 6/7 reports). **No live Power BI Desktop DAX engine execution was performed.**

---

## 1. Executive Summary
- **Total Measures Audited & Generated:** **`50` / `50`** (`0` measures dropped, `0` measure names broken, `0` unsupported profit/margin/CAC/churn/CLV metrics introduced).
- **Display Folders:** `01 Executive` (`15`), `02 Growth` (`7`), `03 Customer` (`7`), `04 Operations` (`12`), `05 Product & Seller` (`9`).
- **Corrections Applied:** **`23` of `50` measures refined** — **`7` critical/high logic fixes** (`Rolling 3M GMV`, `Cumulative GMV`, `Category GMV Share %`, `Previous Month GMV`, and `Order Completion / Cancellation / Unavailable Rates`) plus **`16` hardening, performance, and syntax refinements** (`Previous Year GMV`, `MoM/YoY Growth %`, `Category GMV Rank`, 9 explicit status cross-filter guards, `Categories Active`, and 2 `ALL` → `REMOVEFILTERS` modernizations). *(Zero unsupported profit/margin/CAC/churn/CLV metrics introduced.)*

---

## 2. Detailed Audit Corrections Table

| # | Measure | Severity | Issue Identified in Original DAX | Correction Applied | Expected SQL Parity / Behavior |
|---:|---|---|---|---|---|
| 1 | **`Rolling 3M GMV`** | **CRITICAL** | `AVERAGEX(DATESINPERIOD(DimDate[date_key], ..., -3, MONTH), [Merchandise GMV])` averaged **daily** GMV (~R$30k/d), NOT **monthly** GMV totals (~R$900k/mo), and failed across `year_num` slicers. | Iterates `VALUES('DimDate'[year_month])` inside `REMOVEFILTERS('DimDate')` filtered to `is_complete_reporting_month = TRUE()` over `[EOMONTH-3m+1, EOMONTH]` and computes full-month GMV per month. | Matches `analytics.v_monthly_growth` exactly: `2017-02` = `R$234,223.40`, `2017-03` = `R$296,711.12`, `2018-02` = `R$825,705.11`, `2018-05` = `R$968,145.01`. |
| 2 | **`Cumulative GMV`** | **CRITICAL** | `ALLSELECTED(DimDate[date_key])` failed to remove axis filters on `year_month`, `quarter_num`, or `year_num`, collapsing running totals into single-period values. | Changed to `FILTER(ALLSELECTED('DimDate'), 'DimDate'[date_key] <= MaxDate)` with `MaxDate` captured in a `VAR`. | Matches `R$13,069,228.77` end of complete window (`2018-08`), or `R$13,221,498.11` unfiltered. |
| 3 | **`Category GMV Share %`** | **HIGH** | `ALLSELECTED(DimProduct[category_english])` returned **`100%`** when a slicer picked one category (`health_beauty`) instead of true marketplace share (`9.33%`). | Changed denominator to `REMOVEFILTERS('DimProduct'[category_english])`. | `health_beauty` = **`9.33%`** (`1,233,131.72 / 13,221,498.11`) matching `SQL_DAX_RECONCILIATION.csv`. |
| 4 | **`Category GMV Rank`** | **MODERATE** | `RANKX(ALLSELECTED(...))` ranked blank categories and reset filtered category rank to `1`. | Added `NOT ISBLANK([Merchandise GMV])` guard and switched to `ALL('DimProduct'[category_english])`. | Returns true marketplace rank (`health_beauty` = `#1`); `BLANK()` if zero GMV. |
| 5 | **`Previous Month GMV`** | **HIGH** | Relied on `PREVIOUSMONTH` without month-grain check (`HASONEVALUE` / `SELECTEDVALUE`) or explicit `REMOVEFILTERS('DimDate')`, risking errors under `year_num = 2018` slicer on `2018-01`. | Uses deterministic `EDATE(CurrentMonthStart, -1)` date range with `REMOVEFILTERS('DimDate')` and complete-window guard `> DATE(2017, 2, 1)`. | `2017-02` = `BLANK()`, `2018-02` = `R$924,645.00`, `2018-05` = `R$973,534.09`. |
| 6 | **`Previous Year GMV (YoY Comparable)`** | **MODERATE** | `SAMEPERIODLASTYEAR` invoked without clearing extra `DimDate` slicers (`is_complete_reporting_month`, `year_num`). | Stored `VAR PrevYearDates = SAMEPERIODLASTYEAR('DimDate'[date_key])` and cleared outer filters via `REMOVEFILTERS('DimDate')`. | `2018-02` = `R$234,223.40`, `2018-05` = `R$489,338.25`, `Feb–Aug 2018` subtotal = `R$2,881,657.77` (`+118.40%`). |
| 7 | **`MoM Growth %` & `YoY Growth %`** | **LOW** | Double-evaluated `[Previous Month GMV]` / `[Previous Year GMV]`. | Cached in `VAR` with explicit `IF(ISBLANK(Prev), BLANK(), DIVIDE(Cur - Prev, Prev))`. | Faster execution; identical `BLANK()` on ineligible months. |
| 8 | **`Order Completion / Cancellation / Unavailable Rates`** | **HIGH** | Denominator `[Total Orders]` shrank when cross-filtered by `DimOrderStatus` (turning Completion Rate into `100.00%` on delivered clicks!). | Denominator wrapped with `CALCULATE([Total Orders], REMOVEFILTERS('DimOrderStatus'))`. | Always `97.02%` / `0.63%` / `0.61%` unfiltered, immune to status donut clicks. |
| 9 | **Explicit Status KPIs** (`Delivered/Canceled/Unavailable Orders`, `Delivered Unique Customers`, `Merchandise GMV`, `Freight`, `Payments Delivered`, `Reviewed Orders`, `Delivered Orders (From Items)`, `Products Sold`, `Active Sellers`) | **MODERATE** | Setting `'DimOrderStatus'[order_status] = "delivered"` alone did not clear `DimOrderStatus[status_group]` cross-filters. | Added `REMOVEFILTERS('DimOrderStatus')` alongside explicit `order_status` filter. | Immune to `status_group` donut cross-filters; documented not to place on status-axis breakdown charts. |
| 10 | **`Categories Active (Delivered)`** | **MODERATE** | Passed full `CALCULATETABLE(FactOrderItems, ...)` expanded 112k-row fact table as filter argument (slow & RAM-heavy). | Replaced with `COUNTROWS(FILTER(VALUES('DimProduct'[category_english]), [Delivered Orders (From Items)] > 0))`. | Clean, fast, exact (`74` unfiltered, `1` on `health_beauty`). |
| 11 | **`Customer Segment GMV Share %` & `Seller GMV Share %`** | **LOW** | Used legacy `ALL(...)` syntax inconsistently. | Standardized to modern `REMOVEFILTERS(...)` (exact semantic parity). | Identical values; cleaner readability. |

---

## 3. Deliverables Created / Modified
- **Created:**
  - [`powerbi/CommerceIQ_Measures.tmdl`](../powerbi/CommerceIQ_Measures.tmdl) — Bulk TMDL script (`createOrReplace` + `ref table _Measures`), all `50` measures, descriptions, BRL/`%`/int/decimal formats, 5 display folders.
  - [`powerbi/DAX_VALIDATION_QUERIES.dax`](../powerbi/DAX_VALIDATION_QUERIES.dax) — 10 executable `EVALUATE` blocks covering **all 35 reconciliation cases** + monthly growth table + status cross-filter immunity + product/seller checks.
  - [`powerbi/TMDL_IMPORT_GUIDE.md`](../powerbi/TMDL_IMPORT_GUIDE.md) — Exact manual import & QA instructions.
  - [`reports/PHASE_8_DAX_AUDIT_REPORT.md`](PHASE_8_DAX_AUDIT_REPORT.md) — This report.
- **Updated:**
  - [`powerbi/DAX_MEASURES.md`](../powerbi/DAX_MEASURES.md) — Synchronized with all audited formulas and exact SQL benchmarks.

*(Existing PBIX/PBIP model was NOT directly modified.)*

---

## 4. Next Manual Action
Follow [`powerbi/TMDL_IMPORT_GUIDE.md`](../powerbi/TMDL_IMPORT_GUIDE.md): open **TMDL View** → paste `powerbi/CommerceIQ_Measures.tmdl` → click **Apply** → run `powerbi/DAX_VALIDATION_QUERIES.dax` in **DAX Query View** → confirm every live result matches SQL benchmarks. Share the live output before we begin building the 6 dashboard pages.
