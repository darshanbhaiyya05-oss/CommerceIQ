# CommerceIQ — Phase 8 Report: Power BI Semantic Model & Interactive Dashboard

**Date:** `2026-12-28`  
**Project Root:** `<PROJECT_ROOT>`  
**Final Status:** **PHASE 8 IMPLEMENTATION READY — MANUAL POWER BI BUILD REQUIRED**

> **Transparency Notice:** No fake `.pbix`, `.pbip`, or screenshot artifacts were created. Power BI Desktop is **not installed** on this machine, so Phase 8 cannot be marked `COMPLETED` until you install Power BI Desktop, execute the BI SQL view script, construct `CommerceIQ.pbip`, reconcile DAX results, and save the 6 actual report screenshots.

---

## A. Executive Summary
1. **Finalized Phase 7 with live evidence:** Updated [`PHASE_7_REPORT.md`](PHASE_7_REPORT.md) (**`PHASE 7 COMPLETED — READY FOR PHASE 8`**, `16/16` live checks passed, exit `0`) and [`BUSINESS_INSIGHTS_REPORT.md`](BUSINESS_INSIGHTS_REPORT.md) using exact exported metrics.
2. **Resolved late-delivery review score discrepancy (`2.566` vs. `2.2718`):** Proven **100% due to SLA boundary definition** (exact-timestamp vs. calendar-date against midnight `00:00:00` estimates) across the exact same `96,353` review rows — zero unexplained data loss.
3. **Delivered complete, zero-credential Power BI engineering package:** BI SQL views, read-only role template, validated executive JSON theme, semantic model spec, parameterized Power Query M scripts, governed DAX measure library, 6-page layout & interactivity specs, step-by-step manual build guide, QA checklist, and 35-row SQL↔DAX reconciliation matrix.

---

## B. Environment & Connectivity
- **Power BI Desktop:** **Not Installed** *(checked `PATH`, `Program Files`, `Program Files (x86)`, `WindowsApps`, and `Get-AppxPackage`).* Official download: <https://learn.microsoft.com/power-bi/fundamentals/desktop-get-the-desktop>.
- **PostgreSQL Service:** `postgresql-x64-18` **Running** (`Automatic`) on `127.0.0.1:5432`, database `commerceiq`.
- **System Resources:** Windows 11 Home, `15.63 GB` RAM (`2.54 GB` currently free), `23.52 GB` free disk on `C:`. *(Recommendation: close memory-heavy apps before opening Power BI Desktop; Import mode uses lean BI views with Auto Date/Time disabled.)*
- **Security:** Template role script [`database/powerbi/01_create_readonly_role.sql`](../database/powerbi/01_create_readonly_role.sql) prepared for admin approval. Zero credentials in M, DAX, SQL, JSON, or Markdown.

---

## C. Statistical Consistency Resolution (Phase 2 `2.566` vs. Phase 7 `2.2718`)
Verified directly against `orders_clean.csv` + `reviews_clean.csv` (**exact same `96,353` review rows / `95,824` orders**):

| Metric / Definition | On-Time Reviews | On-Time Mean | Late Reviews | Late Mean | Late 1-Star % |
|---|---:|---:|---:|---:|---:|
| **Phase 2 (Exact Timestamp `del_ts > est_ts`)** | 88,653 rows | 4.2937 | 7,700 rows | **2.5665** | 46.16% |
| **Phase 7 (Calendar-Date `del_date > est_date` — Record Grain)** | 89,944 rows | 4.2900 | 6,409 rows | **2.2710** | 53.74% |
| **Phase 7 (Calendar-Date — Order-Weighted Primary)** | 89,443 orders | **4.2906** | 6,381 orders | **2.2718** | 53.69% |
| **Bridge (`del_date == est_date` promised day)** | — | — | **1,291 rows (`1,280` orders)** | **4.0333** | 8.52% |

- **Exact math check:** `(6,409 × 2.2710 + 1,291 × 4.0333) / 7,700 = 2.5665`. Zero reverse-direction records (`cal_late & !exact_late = 0`).
- **Governance:** Dashboard adopts **calendar-date SLA** (`6,534` late orders; `2.2718` order-weighted late mean vs. `4.2906` on-time; diff `2.0188`; bootstrap 95% CI `[1.9787, 2.0554]`; Spearman `ρ = -0.1762`; rank-biserial `r = 0.638`). Report **`p < 0.001`** (never literal `p = 0.0` float64 underflow). Framed strictly as **association, not causation**.

---

## D. Semantic Model Summary
Full spec in [`powerbi/SEMANTIC_MODEL.md`](../powerbi/SEMANTIC_MODEL.md) and SQL views in [`database/powerbi/02_create_bi_views.sql`](../database/powerbi/02_create_bi_views.sql):
- **6 Conformed Dimensions:** `DimDate` (`852`), `DimOrderStatus` (`8`), `DimOrderGeo` (`27` historical order-time states), `DimCustomer` (`96,096` incl. fixed `2018-10-18` RFM snapshot), `DimProduct` (`32,951`), `DimSeller` (`3,095` — separate from buyer geo!).
- **4 Grain-Separated Facts:** `FactOrders` (`99,441`), `FactOrderItems` (`112,650`), `FactPayments` (`103,886`), `FactReviews` (`99,224` — zero free text!).
- **3 Disconnected Snapshot Tables:** `CohortRetentionSnapshot` (`190`), `CategoryGrowthSnapshot` (`73`), `SellerScorecardSnapshot` (`2,970`).
- **Relationships:** `18` active + `2` inactive (`delivered_date_key`, `review_creation_date_key`) single-direction `*:1` relationships; **`0` bidirectional**; **`0` fact-to-fact**.
- **Excluded:** `staging.*` (`738k` raw geolocation + review text), `dw.dim_geography`, `analytics.v_order_summary` (avoids duplicating order grain).

---

## E. DAX Measures
Complete library in [`powerbi/DAX_MEASURES.md`](../powerbi/DAX_MEASURES.md) organized into 5 folders (`01 Executive`, `02 Growth`, `03 Customer`, `04 Operations`, `05 Product & Seller`). Enforces BRL currency formatting, `is_complete_reporting_month` / `is_yoy_comparable_month` growth guards, `Delivered Orders (From Items)` for product/seller slicing, and `segment_sort_order_snapshot <= 6` for delivered buyer totals.

---

## F. Dashboard Pages & Visual Design
- **Theme:** [`powerbi/commerceiq_theme.json`](../powerbi/commerceiq_theme.json) — Dark Navy `#0F2942`, Teal `#0D9488`, Soft Neutral `#F4F6F9`, White Cards `#FFFFFF`, Green `#16A34A`, Coral `#DC2626`, Charcoal `#1F2937`, `Segoe UI`.
- **6 Widescreen (`1280×720`) Pages** ([`powerbi/PAGE_LAYOUT_SPECIFICATIONS.md`](../powerbi/PAGE_LAYOUT_SPECIFICATIONS.md)): Executive Overview · Sales, Growth & Payments · Customer & Retention Analytics · Product & Category Performance · Regional & Market Analytics · Seller & Operational Performance.

---

## G. SQL & DAX Reconciliation
[`reports/phase_8/SQL_DAX_RECONCILIATION.csv`](phase_8/SQL_DAX_RECONCILIATION.csv) captures **35 reference rows** (`19` unfiltered + `16` filtered: `2018-05`, `health_beauty`, `SP`, `Repeat High-Spend`, seller `4869f7a5dfa277a7dca6462dcf3b52b2`). All `dax_actual_value` entries are honestly marked **`PENDING_POWER_BI_BUILD`** until live Power BI Desktop verification.

---

## H. Interactivity & Manual Build Steps
- Slicer sync matrix, disabled cross-interactions, Reset Filters bookmark, and tooltip rules are documented in `PAGE_LAYOUT_SPECIFICATIONS.md`.
- **Manual steps required:** Follow [`powerbi/DASHBOARD_BUILD_GUIDE.md`](../powerbi/DASHBOARD_BUILD_GUIDE.md) Steps 1–8 (install Power BI Desktop → deploy `02_create_bi_views.sql` → optionally approve/run `01_create_readonly_role.sql` → import theme & queries → wire 18+2 relationships → paste DAX → build 6 pages → complete `VALIDATION_CHECKLIST.md` → capture 6 screenshots into `powerbi/screenshots/`).

---

## I. Files Created or Modified
- **Created:** `database/powerbi/01_create_readonly_role.sql`, `database/powerbi/02_create_bi_views.sql`, `powerbi/commerceiq_theme.json`, `powerbi/SEMANTIC_MODEL.md`, `powerbi/POWER_QUERY.md`, `powerbi/DAX_MEASURES.md`, `powerbi/PAGE_LAYOUT_SPECIFICATIONS.md`, `powerbi/DASHBOARD_BUILD_GUIDE.md`, `powerbi/VALIDATION_CHECKLIST.md`, `powerbi/screenshots/.gitkeep`, `reports/phase_8/SQL_DAX_RECONCILIATION.csv`, `reports/PHASE_8_REPORT.md`.
- **Updated:** `reports/PHASE_7_REPORT.md`, `reports/BUSINESS_INSIGHTS_REPORT.md`, `README.md`.

---

## J. Screenshots & Presentation
`powerbi/screenshots/` is intentionally empty (`.gitkeep` only). No fabricated screenshots exist.

---

## K. Final Status

**PHASE 8 IMPLEMENTATION READY — MANUAL POWER BI BUILD REQUIRED**
