# CommerceIQ — Governed DAX Measure Library (Audited Phase 8.2)

> **Source of Truth for Bulk Import:** Import all **51 audited measures** directly via [`powerbi/CommerceIQ_Measures.tmdl`](CommerceIQ_Measures.tmdl) using Power BI Desktop **TMDL View** (see [`TMDL_IMPORT_GUIDE.md`](TMDL_IMPORT_GUIDE.md)). Audit details & exact bug fixes are recorded in [`reports/PHASE_8_DAX_AUDIT_REPORT.md`](../reports/PHASE_8_DAX_AUDIT_REPORT.md).

- **Currency Format String (BRL):** `"R$ "#,##0.00;-"R$ "#,##0.00;"R$ "0.00`
- **Percentage Format String:** `0.00%`
- **Integer Format String:** `#,##0`
- **Decimal Format String:** `0.00` | **Score Format String:** `0.000`

> **CRITICAL FILTERING RULE:**  
> `DimProduct` and `DimSeller` filter **`FactOrderItems` ONLY** — never `FactOrders`, `FactPayments`, or `FactReviews`. On Page 4 (Product & Category) and Page 6 (Seller commercial KPIs), use **`Delivered Orders (From Items)`**, NOT `[Delivered Orders]`. Explicit lifecycle measures apply `REMOVEFILTERS('DimOrderStatus')` — **never** place `[Delivered Orders]` on a status-axis donut chart (use `[Total Orders]`).

---

## 1. Executive & Financial Measures *(Folder: `01 Executive` — 15 measures)*

| Measure | Audited DAX Logic | Expected Unfiltered Value |
|---|---|---:|
| `Total Orders` | `DISTINCTCOUNT('FactOrders'[order_id])` | `99,441` |
| `Delivered Orders` | `CALCULATE([Total Orders], REMOVEFILTERS('DimOrderStatus'), 'DimOrderStatus'[order_status] = "delivered")` | `96,478` |
| `Canceled Orders` | `CALCULATE([Total Orders], REMOVEFILTERS('DimOrderStatus'), 'DimOrderStatus'[order_status] = "canceled")` | `625` |
| `Unavailable Orders` | `CALCULATE([Total Orders], REMOVEFILTERS('DimOrderStatus'), 'DimOrderStatus'[order_status] = "unavailable")` | `609` |
| `Total Unique Customers` | `DISTINCTCOUNT('FactOrders'[customer_unique_id])` | `96,096` |
| `Delivered Unique Customers` | `CALCULATE(DISTINCTCOUNT('FactOrders'[customer_unique_id]), REMOVEFILTERS('DimOrderStatus'), 'DimOrderStatus'[order_status] = "delivered")` | `93,358` |
| `Merchandise GMV` | `CALCULATE(SUM('FactOrderItems'[price]), REMOVEFILTERS('DimOrderStatus'), 'DimOrderStatus'[order_status] = "delivered")` | **`R$13,221,498.11`** |
| `Freight Value (Delivered)` | `CALCULATE(SUM('FactOrderItems'[freight_value]), REMOVEFILTERS('DimOrderStatus'), 'DimOrderStatus'[order_status] = "delivered")` | **`R$2,198,275.64`** |
| `Gross Order Value (Delivered)` | `[Merchandise GMV] + [Freight Value (Delivered)]` | **`R$15,419,773.75`** |
| `Recorded Payment Value (Delivered)` | `CALCULATE(SUM('FactPayments'[payment_value]), REMOVEFILTERS('DimOrderStatus'), 'DimOrderStatus'[order_status] = "delivered")` | **`R$15,422,461.77`** |
| `Recorded Payment Value (All Statuses)` | `SUM('FactPayments'[payment_value])` | `R$16,008,872.12` |
| `Average Order Value (AOV)` | `DIVIDE([Merchandise GMV], [Delivered Orders])` *(excl. freight)* | **`R$137.04`** |
| `Order Completion Rate` | `DIVIDE([Delivered Orders], CALCULATE([Total Orders], REMOVEFILTERS('DimOrderStatus')))` | `97.02%` |
| `Cancellation Rate` | `DIVIDE([Canceled Orders], CALCULATE([Total Orders], REMOVEFILTERS('DimOrderStatus')))` | `0.63%` |
| `Unavailable Order Rate` | `DIVIDE([Unavailable Orders], CALCULATE([Total Orders], REMOVEFILTERS('DimOrderStatus')))` | `0.61%` |

---

## 2. Growth & Time-Intelligence Measures *(Folder: `02 Growth` — 7 measures)*

*Complete reporting window: `2017-02`–`2018-08` (`19` months, sum = `R$13,069,228.77`). Comparable YoY window: `Feb–Aug 2017 vs. 2018` (`R$2,881,657.77` → `R$6,293,480.12`, **`+118.40%`**).*

- `Monthly Merchandise GMV (Complete Only)` — restricts `[Merchandise GMV]` to `is_complete_reporting_month = TRUE()`.
- `Previous Month GMV` — deterministic `EDATE` month shift with `REMOVEFILTERS('DimDate')`, returns `BLANK()` on `2017-02`, incomplete months, and multi-month totals.
- `MoM Growth %` — cached `VAR` comparison with `IF(ISBLANK(PrevGMV), BLANK(), DIVIDE(...))`.
- `Previous Year GMV (YoY Comparable)` — `SAMEPERIODLASTYEAR` stored in `VAR` + `REMOVEFILTERS('DimDate')`, restricted to `Feb–Aug 2018`.
- `YoY Growth %` — cached `VAR` YoY `%` strictly on comparable `Feb–Aug 2018`.
- **`Rolling 3M GMV` *(Fixed!)*** — averages **monthly GMV totals** via `VALUES('DimDate'[year_month])` inside `is_complete_reporting_month = TRUE()` across `[EOMONTH-3m+1, EOMONTH]` (matches SQL `v_monthly_growth` exactly: `2017-02` = `R$234,223.40`, `2017-03` = `R$296,711.12`, `2018-02` = `R$825,705.11`, `2018-05` = `R$968,145.01`).
- **`Cumulative GMV` *(Fixed!)*** — uses `FILTER(ALLSELECTED('DimDate'), 'DimDate'[date_key] <= MaxDate)` so running totals work at `date_key`, `year_month`, `year_quarter`, and `year_num` grains (`R$13,069,228.77` in complete window; `R$13,221,498.11` unfiltered).

---

## 3. Customer & Retention Measures *(Folder: `03 Customer` — 7 measures)*

*Fixed historical snapshot as of **`2018-10-18`**. Ordinary date slicers do NOT recalculate RFM segments.*

| Measure | Expected Unfiltered Value |
|---|---:|
| `Delivered Repeat Customers (Snapshot)` | `2,801` |
| `Delivered Repeat Customers (Distinct Day Snapshot)` | `2,015` |
| `Delivered Customers (Snapshot)` | `93,358` |
| `Repeat Purchase Rate (Order-ID)` | `3.00%` |
| `Customer Segment GMV (Snapshot)` | `R$13,221,498.11` |
| `Customer Segment GMV Share %` | `100.00%` *(Repeat High-Spend = `3.60%`)* |
| `Observed Avg Customer Spend` | `R$141.62` |

---

## 4. Operational, SLA & Review Measures *(Folder: `04 Operations` — 12 measures)*

*Approved **calendar-date SLA** (`FactOrders[is_late_delivery]`). Statistical framing: "Delivery delays are associated with lower customer satisfaction" (not causation).*

| Measure | Expected Unfiltered Value |
|---|---:|
| `SLA-Eligible Orders` | `96,470` |
| `Late Deliveries` | `6,534` |
| `On-Time Deliveries` | `89,936` |
| `On-Time Delivery Rate` | `93.23%` |
| `Late Delivery Rate` | `6.77%` |
| `Average Delivery Duration (Days)` | `12.56` |
| `Reviewed Orders (Delivered)` | `95,832` |
| `Review Coverage (Delivered)` | `99.33%` |
| `Avg Review Score (Record Grain)` | `4.086` *(all statuses)* |
| `Avg Review Score (Order-Weighted)` | `4.087` *(all statuses)* |
| `Avg Review Score (On-Time Delivered)` | `4.291` (`4.2906`, `n = 89,443`) |
| `Avg Review Score (Late Delivered)` | `2.272` (`2.2718`, `n = 6,381`) |

---

## 5. Product, Category & Seller Measures *(Folder: `05 Product & Seller` — 10 measures)*

| Measure | Audited Behavior / Benchmark |
|---|---|
| `Delivered Orders (From Items)` | `96,478` unfiltered; `8,647` on `health_beauty`; `1,124` on top seller |
| `Products Sold (Delivered)` | `32,216` unfiltered; `2,397` on `health_beauty` |
| `Categories Active (Delivered)` | Fast `COUNTROWS(FILTER(VALUES(...)))` → `74` unfiltered; `1` on `health_beauty` |
| `Freight-to-GMV %` | `16.63%` unfiltered |
| `Category GMV Share %` | Uses `REMOVEFILTERS('DimProduct'[category_english])` → **`9.33%`** on `health_beauty` |
| `Category Cumulative GMV %` | Descending Pareto cumulative share (`ISINSCOPE` guarded; `health_beauty` = **`9.33%`**, top `18` reach **`~80%`**, `74th` = **`100.00%`**) |
| `Category GMV Rank` | `ALL('DimProduct'[category_english])` + blank guard → **`1`** on `health_beauty` |
| `Active Sellers (Delivered)` | `2,970` unfiltered |
| `Seller GMV Share %` | Uses `REMOVEFILTERS('DimSeller')` → **`1.7168%`** on `#1` seller |
| `Single-Seller Late Rate (Scorecard)` | Ratio on `SellerScorecardSnapshot` strictly using single-seller orders |
