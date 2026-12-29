# Business KPI Specification — CommerceIQ (`analytics` ↔ Future DAX Contract)

> Authoritative definition contract for all **19 mandatory KPIs** across PostgreSQL `analytics.*` views and future Power BI DAX measures. Monetary unit: **BRL (Brazilian Real, native currency)**. All monetary aggregations use exact PostgreSQL `NUMERIC`.

| # | KPI Name | Business Purpose | Mathematical Formula | Source Table / View | Status & Period Filter | Aggregation Grain | Null Handling & Limitations |
|---:|---|---|---|---|---|---|---|
| 1 | **Total Orders** | Overall marketplace demand | `COUNT(DISTINCT order_id)` | `dw.fact_orders` | All 8 statuses | Order | Never sum across item/payment/review joins |
| 2 | **Delivered Orders** | Completed fulfillment volume | `COUNT(DISTINCT order_id)` WHERE `order_status = 'delivered'` | `dw.fact_orders` | `delivered` only | Order | Includes 8 delivered orders lacking delivery timestamp |
| 3 | **Merchandise GMV** | Primary top-line sales (excl. shipping) | `SUM(price)` | `dw.fact_order_items` | `order_status = 'delivered'` | Line item | BRL only; **not** revenue net of refunds/discounts or profit |
| 4 | **Delivered Freight Value** | Total shipping charges billed to buyers | `SUM(freight_value)` | `dw.fact_order_items` | `order_status = 'delivered'` | Line item | Shipping *charged*, **not** carrier cost or shipping margin |
| 5 | **Gross Order Value** | Total merchandise + shipping billed | `SUM(price + freight_value)` | `dw.fact_order_items` | `order_status = 'delivered'` | Line item | Differs slightly from recorded payments (`+R$2,688.02` net on delivered) |
| 6 | **Recorded Payment Value** | Payment transactions captured | `SUM(payment_value)` | `dw.fact_payments` | Documented explicitly: **All** (`R$16.01M`) vs. **Delivered** (`R$15.42M`) | Payment row | **Not** confirmed net cash settlement or profit |
| 7 | **Average Order Value (AOV)** | Average merchandise basket per delivered order | `Delivered Merchandise GMV / NULLIF(Delivered Orders, 0)` | `analytics.v_order_summary` / `dw.fact_order_items` + `dw.fact_orders` | `order_status = 'delivered'` | Order ratio | Excludes freight (always label *GMV AOV, excl. freight*); compute as ratio, never avg of averages |
| 8 | **Total Unique Customers** | Total distinct buyer reach | `COUNT(DISTINCT customer_unique_id)` | `dw.dim_customers` / `dw.fact_orders` | All statuses | Persistent buyer | **Never** use order-level `customer_id` |
| 9 | **Delivered Unique Customers** | Distinct buyers with completed orders | `COUNT(DISTINCT customer_unique_id)` | `dw.fact_orders` | `order_status = 'delivered'` | Persistent buyer | Excludes buyers whose only orders were canceled/unavailable |
| 10 | **Order Completion Rate** | Share of placed orders delivered | `Delivered Orders / NULLIF(Total Orders, 0) * 100` | `dw.fact_orders` | All statuses | Order ratio | Near-end-of-window orders may still be in-transit (`shipped`) |
| 11 | **Cancellation Rate** | Share of placed orders canceled | `COUNT(canceled) / NULLIF(Total Orders, 0) * 100` | `dw.fact_orders` | `order_status = 'canceled'` | Order ratio | Kept strictly **separate** from `unavailable` |
| 12 | **Unavailable Order Rate** | Share of orders marked unavailable | `COUNT(unavailable) / NULLIF(Total Orders, 0) * 100` | `dw.fact_orders` | `order_status = 'unavailable'` | Order ratio | Distinct operational failure mode (inventory/fulfillment unavailability) |
| 13 | **Average Delivery Duration** | Mean fulfillment lead time (days) | `AVG(delivery_duration_days)` | `dw.fact_orders` | `is_eligible_for_delivery_kpi = TRUE` | Eligible order | Excludes 8 delivered missing-date & non-delivered orders; skewed right (`306` >60d outliers) |
| 14 | **Late Delivery Rate** | Share arriving after promised calendar day | `COUNT(is_late_delivery = TRUE) / NULLIF(COUNT(eligible), 0) * 100` | `dw.fact_orders` | `is_eligible_for_delivery_kpi = TRUE` | Eligible order | Primary rule: **calendar-date** comparison (`6,534 / 96,470 = 6.77%`); exact-ts sensitivity = `8.11%` |
| 15 | **On-Time Delivery Rate** | Share arriving on or before promised day | `COUNT(is_late_delivery = FALSE) / NULLIF(COUNT(eligible), 0) * 100` | `dw.fact_orders` | `is_eligible_for_delivery_kpi = TRUE` | Eligible order | Ineligible orders have `NULL` SLA flag (never counted as on-time) |
| 16 | **Average Review Score** | Customer satisfaction rating (1–5) | **Record-grain:** `AVG(review_score)` on `dw.fact_reviews`; **Order-weighted:** `AVG(order_avg_review_score)` on `v_order_summary` | `dw.fact_reviews` / `analytics.v_order_summary` | Explicitly state *All* vs. *Delivered* | Review row vs. Order | `547` orders have >1 review; `789` `review_id`s span >1 order; `768` unreviewed orders |
| 17 | **Repeat Purchase Rate** | Share of buyers placing ≥2 qualifying orders | `COUNT(buyers with ≥2 delivered orders) / NULLIF(Delivered Unique Customers, 0) * 100` | `dw.fact_orders` | `order_status = 'delivered'` | Persistent buyer | `29.55%` of repeat transitions occur same-day; fixed historical window (**no** confirmed churn) |
| 18 | **Monthly Growth Rate (MoM)** | Short-term GMV / order momentum | `(Current − Prior Month) / NULLIF(Prior Month, 0) * 100` | `analytics.v_monthly_growth` | **Complete months only** (`2017-02`..`2018-08`) | Month | `NULL` for first complete month (`2017-02`) and all incomplete boundary months |
| 19 | **Year-over-Year Growth (YoY)** | Seasonally aligned annual growth | `(Month_t − Month_{t-12}) / NULLIF(Month_{t-12}, 0) * 100` | `analytics.v_monthly_growth` | **`is_yoy_comparable_month = TRUE` (Feb–Aug)** | Month (exact −12m join) | True `t - INTERVAL '12 months'` lookup (never blind `LAG(12)`); only 7 overlapping complete months |

## Reporting Date Policy
- **Primary reporting date for all sales, order, payment & executive KPIs:** `purchase_date_key` (`order_purchase_timestamp::DATE`).
- **Delivery SLA reporting date:** `purchase_date_key` (cohort view) or `delivered_date_key` (operational throughput — explicitly stated per visual).
- **Review reporting date:** `purchase_date_key` (aligned to order) or `review_creation_date_key` (survey volume).

## Excluded / Out-of-Scope Metrics
Net profit, gross margin, COGS, CAC, marketing ROI/ROAS, website conversion rate, cart abandonment, confirmed customer churn, and true future CLV are **excluded** due to unavailable source data.
