# SQL Query Catalog — CommerceIQ (Phase 6)

Documents how each script in `database/analytics/` demonstrates practical analytical SQL skills while answering concrete business questions.

| Script | Business Question Answered | SQL Techniques Demonstrated |
|---|---|---|
| `01_order_summary.sql` | What is the true, duplicate-free order-level profile (items, payments, reviews, SLA)? | Multi-layer CTEs, separate grain pre-aggregation, `LEFT JOIN` preservation, `COALESCE` vs. NULL distinction |
| `02_executive_kpis.sql` | How did the marketplace perform overall across orders, GMV, customers, and SLAs? | Conditional aggregation (`FILTER (WHERE ...)`), `NULLIF()` safe division, distinct counting |
| `03_sales_growth.sql` | What are the MoM/YoY trends, rolling 3-month momentum, and peak sales months? | `LAG()`, exact date-shifted self-join (`INTERVAL '12 months'`) for YoY, `SUM() OVER()`, `AVG() OVER()` 3M window, `RANK()`, `DENSE_RANK()`, `ROW_NUMBER()` |
| `04_product_category.sql` | Which product categories drive 80% of GMV (Pareto)? | Window cumulative share (`SUM() OVER (ORDER BY ... ROWS UNBOUNDED PRECEDING)`), Pareto threshold tagging, `DENSE_RANK()` |
| `05_regional_analytics.sql` | Which Brazilian regions and states generate demand, freight burden, and late deliveries? | Historical order-time geography joins, correlated/scalar share-of-total denominators, separate seller-count CTE |
| `06_payment_analytics.sql` | How do buyers pay (credit installments, boleto, voucher) and how common are split payments? | Native payment-fact aggregation, `FILTER (WHERE ...)`, `COUNT(DISTINCT)` non-additivity safety |
| `07_seller_delivery.sql` | Who are the top sellers, how concentrated is GMV, and where do delivery SLAs slip? | Seller ranking/share windows, multi-seller-order subquery flag, `PERCENTILE_CONT(0.5)` median delivery duration |
| `08_review_analytics.sql` | What is review coverage, score mix, and the difference between record-grain vs. order-weighted ratings? | Two-stage order-level averaging CTE vs. record-grain average, safe `LEFT JOIN` coverage ratio |
| `09_financial_reconciliation.sql` | Where and why do recorded payments differ from item + freight gross order values? | Exact `NUMERIC` arithmetic, `ABS()`, `CASE` bucket classification, preservation of missing-item/missing-payment exceptions |
| `10_validate_analytics.sql` | Do all `analytics` views reconcile exactly to Phase 5 warehouse benchmarks? | Automated cross-view assertion queries checking counts, GMV, freight, payments, SLA, and fan-out zero-drift |
