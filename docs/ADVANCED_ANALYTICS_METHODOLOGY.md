# Advanced Analytics Methodology & Power BI Blueprint — CommerceIQ (Phase 7)

## 1. Historical Reference Cutoff
- **Snapshot Reference Date (Recency):** **`2018-10-18`** (day after max `order_purchase_timestamp` = `2018-10-17 17:30:18`). Recency is **never** computed against today's wall-clock date.
- **Complete Reporting Window:** **`2017-02` to `2018-08`** (`19` months with 100% active calendar days).
- **YoY Comparison Window:** **`Feb–Aug 2017` vs. `Feb–Aug 2018`** (`7` overlapping complete months).

## 2. Modified RFM-Inspired Customer Segmentation Rules
Because **`97.00%`** of delivered customers placed exactly `1` order, conventional 5-tier Frequency scoring collapses. We define **6 mutually exclusive, collectively exhaustive, deterministic segments** over the `93,358` delivered customers:

| Priority | Segment Name | Exact Deterministic Rule (BRL Observed Merchandise GMV) | Business Rationale |
|---:|---|---|---|
| 1 | **Repeat High-Spend** | `delivered_orders >= 2` AND `observed_gmv_brl >= 250.00` | Highest-engagement repeat buyers above ~P90 spend |
| 2 | **Other Repeat Buyers** | `delivered_orders >= 2` AND `observed_gmv_brl < 250.00` | Repeat buyers with lower observed spend (note same-day caveat!) |
| 3 | **Recent High-Spend One-Time** | `delivered_orders = 1` AND `recency_days <= 180` AND `observed_gmv_brl >= 250.00` | Recent high-value buyers inside observed window |
| 4 | **Recent Regular One-Time** | `delivered_orders = 1` AND `recency_days <= 180` AND `observed_gmv_brl < 250.00` | Recently active standard single-order buyers |
| 5 | **Older High-Spend One-Time** | `delivered_orders = 1` AND `recency_days > 180` AND `observed_gmv_brl >= 250.00` | Earlier high-value buyers (**not** labeled "churned"!) |
| 6 | **Older Regular One-Time** | `delivered_orders = 1` AND `recency_days > 180` AND `observed_gmv_brl < 250.00` | Baseline historical single-order buyers |

*(Note: `recency_days <= 180` ≈ orders placed on/after `2018-04-21`; `observed_gmv_brl >= 250.00` is a clean business-readable threshold near the P85–P90 delivered spend distribution. No customer is ever labeled "confirmed churned" or assigned "true future CLV".)*

## 3. Repeat Purchase Diagnostics
We report **both** definitions side-by-side to avoid overstating retention:
- **Order-ID definition:** `>= 2` distinct delivered `order_id`s (`2,801` / `93,358` = `3.00%`).
- **Distinct-day definition:** `>= 2` distinct delivered `purchase_date_key` calendar dates (removes same-day split/consecutive checkouts!).

## 4. Cohort Retention Methodology
- Cohort = customer's **first observed delivered purchase month** across **all available history** (`2016-09..2018-08`) so known earlier buyers are never misclassified as new.
- Reporting filter displays cohorts in the complete window (`2017-02..2018-08`), and **only includes `(cohort_month, period_index)` pairs where `cohort_month + period_index <= '2018-08'`** — future/incomplete periods are **excluded (`NULL`), never coded as `0%`**.
- **Left-censoring:** Buyers before `2016-09` are unobserved. **Right-censoring:** Newer cohorts have fewer observable months.

## 5. Seller Scorecard & Single-Seller Operational Subset
- Commercial GMV metrics (`delivered_gmv_brl`, `items_sold`, `distinct_delivered_orders`, category diversity) cover **all `2,970` delivered-active sellers**.
- Order-level delivery SLA & review diagnostics restrict strictly to **`single-seller delivered orders`** (so order-level delays/reviews are never falsely blamed on one seller in a multi-seller order) with a documented minimum sample threshold (`>= 30` SLA-eligible single-seller orders for ranked SLA comparisons).

## 6. Statistical Methods (Delivery Timeliness vs. Review Scores)
- **Primary Unit:** Order-level equal-weighted average review score (`v_order_summary`, eligible delivered reviewed orders) **and** review-record sensitivity check.
- **Spearman Rank Correlation (`ρ`):** Non-parametric monotonic association between delay days (`actual_date − estimated_date`) and review score (no normality assumption).
- **Mann–Whitney U Test:** Non-parametric comparison of on-time vs. late delivered orders, plus **rank-biserial correlation `r`** (effect size!) and **bootstrap 95% CI** for the mean difference (1,000 deterministic resamples, seed `42`).
- **Dependence & Bias Caveat:** Acknowledges repeat-customer dependence (`3%`), shared `review_id`s (`789`), unreviewed orders (`646` delivered), and confounding factors (product defects, wrong items, carrier issues). Strict wording: **"Delivery delays are associated with lower customer satisfaction."** (never causal proof!).

## 7. Phase 8 Power BI Dashboard Blueprint (6 Core Pages)

| Page | Business Objective | Target KPIs | Primary Data Source (Dynamic vs. Snapshot) | Recommended Visuals & Filters |
|---|---|---|---|---|
| **1. Executive Overview** | Single-screen marketplace health | GMV, Delivered Orders, AOV, Completion %, Late %, Avg Review | Dynamic `dw.*` star schema (`dim_date` + `dim_order_status`) | KPI cards, monthly GMV/order combo, region bar, status donut; date & region slicers |
| **2. Sales, Growth & Payments** | Momentum, seasonality & payment mix | MoM %, exact YoY %, Rolling 3M GMV, Payment Share, Avg Installments | `dw.fact_order_items` / `fact_payments` + `analytics.v_monthly_growth` | Trend line, YoY grouped bar (`Feb–Aug`), payment bar, installment histogram |
| **3. Customer & Retention** | Buyer concentration & repeat reality | Unique Buyers, Repeat % (order vs. day), Segment GMV Share, Cohort M+1 | `analytics.v_customer_segments` / `v_customer_cohort_retention` *(snapshot)* | Segment count vs. GMV bars, spend histogram, compact cohort heatmap |
| **4. Product & Category** | Demand drivers, Pareto & YoY growth | Category GMV, Top-18 Share, YoY Δ BRL & %, Freight % | `dw.fact_order_items` + `dim_products` + `analytics.v_category_growth` | Pareto chart, opportunity scatter (GMV vs. YoY %), top-15 table |
| **5. Regional & Market** | Geographic demand, freight & SLA | Region/State GMV, AOV, Freight %, Late %, Seller Density | `dw.fact_orders` (order-time geo!) + `dim_geography` + `dim_sellers` | Brazil filled/bubble map, state bar, seller-vs-buyer comparison |
| **6. Seller & Operations** | SLA compliance & satisfaction link | Median/Mean Duration, Late %, On-Time vs. Late Review Score | `dw.fact_orders` + `fact_reviews` + `analytics.v_seller_scorecard` | Delivery histogram, on-time vs. late stacked score bar, seller scorecard table (`>= 30` orders filter) |
