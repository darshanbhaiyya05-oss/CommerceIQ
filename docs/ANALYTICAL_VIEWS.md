# Analytical Views Catalog — CommerceIQ (`analytics` Schema)

All views are created inside PostgreSQL schema `analytics` via `database/analytics/01`–`09` (read-only over `dw.*`, zero data duplication).

| View Name | Script | Grain | Purpose | Power BI Role / Additivity Notes |
|---|---|---|---|---|
| `analytics.v_order_summary` | `01_order_summary.sql` | **1 row / `order_id` (`99,441`)** | Safe pre-aggregated cross-fact order view joining CTE-rolled items, payments & reviews onto `fact_orders` | Safe order-level extract/audit view; preserves unmatched orders (`775` no-item, `1` no-payment, `768` no-review) |
| `analytics.v_executive_kpis` | `02_executive_kpis.sql` | 1 summary row | Headline reconciled executive KPI contract across all core metrics | Reference card validation (use native `dw.*` star model for dynamic slicer filtering!) |
| `analytics.v_order_status_summary` | `02_executive_kpis.sql` | 1 row / `order_status` (`8`) | Counts, shares, GMV & payments broken down by all 8 statuses | Separates `canceled` and `unavailable` cleanly |
| `analytics.v_monthly_sales` | `03_sales_growth.sql` | 1 row / calendar `year_month` | Monthly orders, GMV, freight, gross, AOV, unique buyers, completion & period flags | Dynamic time-series reporting; preserves missing `2016-11` gap visibility |
| `analytics.v_yearly_sales` | `03_sales_growth.sql` | 1 row / `year_num` | Annual summary with active/complete month counts | Flags partial years (`2016`, `2018`) |
| `analytics.v_monthly_growth` | `03_sales_growth.sql` | 1 row / `year_month` (complete window) | MoM %, exact 12-month YoY %, rolling 3M GMV, cumulative GMV, `RANK`/`DENSE_RANK`/`ROW_NUMBER` | Restricts growth calculations to `2017-02..2018-08` & YoY to Feb–Aug |
| `analytics.v_category_performance` | `04_product_category.sql` | 1 row / `category_english` | Delivered GMV, items, distinct orders, products, freight, Pareto cumulative share & rank | **Caution:** `distinct_delivered_orders` is **non-additive** across categories |
| `analytics.v_product_performance` | `04_product_category.sql` | 1 row / `product_id` (sold delivered) | Product-level GMV, units, orders, avg price, freight, category & rank | Anonymized `product_id` only (no SKU titles available) |
| `analytics.v_regional_performance` | `05_regional_analytics.sql` | 1 row / IBGE `macro_region` (`5`) | Orders, delivered, unique buyers, GMV, AOV, freight, completion & late SLA rate | Uses **historical order-time** customer geography |
| `analytics.v_state_performance` | `05_regional_analytics.sql` | 1 row / `order_state` (`27`) | State-level KPIs, GMV contribution %, SLA & seller count context | Keeps customer and seller state counts clearly distinct |
| `analytics.v_payment_performance` | `06_payment_analytics.sql` | 1 row / `payment_type` (`5`) | Payment value, txns, distinct orders, share %, avg installments, zero-value & split stats | **Caution:** `distinct_orders` is **non-additive** across payment types |
| `analytics.v_seller_performance` | `07_seller_delivery.sql` | 1 row / `seller_id` (delivered active) | Seller GMV, items, distinct orders, share %, rank, multi-seller order count flag | Flags multi-seller orders to prevent misattributing order-level delays |
| `analytics.v_delivery_performance` | `07_seller_delivery.sql` | 1 row / `(year_month, macro_region)` | SLA-eligible orders, on-time/late counts, late %, avg/median duration | Calendar-date SLA rule; excludes ineligible orders cleanly |
| `analytics.v_review_performance` | `08_review_analytics.sql` | 1 row / `review_score` (`1..5`) | Score counts, shares, delivered-only breakdown | Review-record grain |
| `analytics.v_review_summary_metrics` | `08_review_analytics.sql` | 1 summary row | Review coverage %, review-record avg vs. order-weighted avg (All & Delivered) | Clearly contrasts the two averaging grains |
| `analytics.v_payment_reconciliation` | `09_financial_reconciliation.sql` | **1 row / `order_id` (`99,441`)** | `merch + freight = gross` vs. `recorded_payment_value`, `abs_discrepancy`, bucket & missing flags | Preserves legitimate business exceptions (no forced adjustments) |
