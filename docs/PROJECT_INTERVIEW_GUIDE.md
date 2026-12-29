# CommerceIQ — Technical & Business Interview Guide

Concise talking points backed by verified project metrics and architecture decisions.

---

## 1. End-to-End Architecture ("Walk me through this project")
- **Lifecycle:** Raw Olist CSVs (`9` files, `120.34 MiB`, SHA-256 verified) → Python preprocessing (`10` clean staging CSVs, `47/47` checks) → PostgreSQL `18.6` warehouse (`staging`, `dw`, `analytics` schemas; `6` dimensions, `4` grain-separated facts) → Psycopg 3 bulk `COPY` ETL (atomic transactions, idempotent no-op re-runs) → `27` SQL views (`16` core/executive + `11` advanced) + `6` lean BI views → Power BI constellation semantic model + `51` governed DAX measures + `6` interactive pages.
- **Key Proof Point:** Prevented a **`+28.55%` payment inflation (`+R$4.57M`)** and **`+5.02%` GMV inflation (`+R$682k`)** that occurred when naively joining `orders × items × payments × reviews`.

## 2. Data Cleaning Decisions
- **Immutable Raw Layer:** Zero in-place edits; SHA-256 baseline in `docs/DATASET_MANIFEST.csv`.
- **Geolocation (`1,000,163` → `738,332` → `19,177`):** Removed `261,831` exact duplicates, filtered `31` out-of-Brazil coordinates, normalized cities/accents, preserved 5-digit leading-zero CEPs, computed median coordinates per prefix, added `162` fallback entries without inventing coordinates.
- **Honest Nulls & Typos:** Renamed `lenght` → `length`; preserved `610` unknown categories (`Unknown`), `2` manual PT→EN translations (with `translation_source` provenance), `9` zero-payment rows distinct from `1` missing-payment order, and `4` seller `2020` `shipping_limit_date` outliers.
- **Customer IDs:** Separated order-specific `customer_id` (`99,441`) from persistent `customer_unique_id` (`96,096`).

## 3. Star Schema & Fact-Table Grain
- **Why Multi-Fact Constellation (not 1 wide fact table)?** Source data has 4 distinct natural grains:
  - `dw.fact_orders`: 1 row / `order_id` (`99,441`) — lifecycle & SLA
  - `dw.fact_order_items`: 1 row / `(order_id, order_item_id)` (`112,650`) — GMV & freight
  - `dw.fact_payments`: 1 row / `(order_id, payment_sequential)` (`103,886`) — payments (**no product/seller FK**)
  - `dw.fact_reviews`: 1 row / `(review_id, order_id)` (`99,224`) — scores (**composite PK because `review_id` alone has `789` shared IDs & `547` multi-review orders!**)
- **Conformed Historical Geography:** Propagated verified order-time `order_state` and `order_macro_region` into `v_bi_dim_order_geo` (`27` rows) + all 4 BI fact views via safe many-to-one joins to `fact_orders` — keeping seller geography separate on `DimSeller`.

## 4. ETL Engineering Highlights
- **Bulk Loading:** Psycopg 3 `COPY FROM STDIN` (not row-by-row `INSERT`), loading ~`1.3M` total staging/DW rows in `119.064s` (`INITIAL_LOAD`).
- **Atomicity & Safety:** Full transaction rollback (verified during an earlier disk-space failure!), `38/38` automated post-load checks, and exact multiset equivalence verified on repeat run (`IDEMPOTENT_NOOP_CHECK`, `35.4728s`, `0` duplicates).
- **Security:** Zero hardcoded passwords; interactive `getpass` entry; `.env` excluded from Git; optional read-only BI role template (`commerceiq_bi_ro`).

## 5. SQL Joins, CTEs & Window Functions
- **Fan-Out-Free Order Summary (`v_order_summary`):** Pre-aggregates items, payments, and reviews inside **separate CTEs** before `LEFT JOIN`ing onto `fact_orders` (`99,441` exact rows).
- **Window Functions (`v_monthly_growth`, `v_category_performance`, `v_seller_scorecard`):** `LAG()` for MoM, exact **`month_start - INTERVAL '12 months'`** self-join for YoY (never blind `LAG(12)`!), `AVG() OVER (ROWS BETWEEN 2 PRECEDING AND CURRENT ROW)` for rolling 3M, `SUM() OVER()` for cumulative Pareto, `RANK()`/`DENSE_RANK()`/`ROW_NUMBER()`, `FILTER (WHERE ...)`, and `NULLIF(..., 0)`.

## 6. DAX Measures & Filter Context ("Hardest DAX bug you solved?")
- **`Rolling 3M GMV` Bug:** Original `AVERAGEX(DATESINPERIOD(date_key, ..., -3, MONTH), [Merchandise GMV])` averaged **daily** GMV (~R$30k/d), not **monthly** totals (~R$900k/mo). Fixed by iterating `VALUES('DimDate'[year_month])` inside `REMOVEFILTERS('DimDate')` filtered to `is_complete_reporting_month = TRUE()`.
- **`Cumulative GMV` Bug:** `ALLSELECTED('DimDate'[date_key])` failed on `year_month` charts; fixed to `FILTER(ALLSELECTED('DimDate'), 'DimDate'[date_key] <= MaxDate)`.
- **`Category GMV Share %`:** Switched `ALLSELECTED` → `REMOVEFILTERS('DimProduct'[category_english])` so filtering `health_beauty` returns true **`9.33%`**, not `100%`.
- **Status Cross-Filter Immunity:** Wrapped denominator of `Order Completion Rate` with `REMOVEFILTERS('DimOrderStatus')` so clicking a status donut never yields `100%`.
- **Product/Seller Scope:** Used `Delivered Orders (From Items)` so single-direction `DimProduct`/`DimSeller → FactOrderItems` relationships never produce wrong counts from `FactOrders`.
- **Pareto (`Category Cumulative GMV %`):** Uses `CALCULATETABLE(ADDCOLUMNS(VALUES(...), "@GMV", [Merchandise GMV]), REMOVEFILTERS(...))` + `ISINSCOPE` guard so `18` of `74` categories trace to `~80%`.

## 7. RFM Segmentation, Cohorts & Pareto
- **Why Modified RFM?** `97.00%` of delivered buyers placed only `1` order — classic 5-tier Frequency quintiles collapse! Instead built `6` mutually exclusive, deterministic segments anchored to `2018-10-18` (Repeat ≥2, Recent ≤180d, High-Spend ≥R$250) with **zero churn labels**.
- **Cohort Retention Reality:** Used all prior history (`2016-09`+) to assign first-observed cohort; excluded right-censored future cells beyond `2018-08` (never `0%`). Result: average M+1 retention = **`0.487%`** — proving Olist operated as an acquisition-driven marketplace.
- **Pareto:** `18` of `74` categories (`24.32%`) and `8,352` of `32,216` products (`25.93%`) drive `80%` of delivered GMV.

## 8. Statistical Rigor & Correlation vs. Causation
- **Non-Parametric Choice:** Review scores are bounded ordinal (`1–5`) and heavily left-skewed; used **Spearman ρ** (`−0.1762`), **Mann–Whitney U**, **rank-biserial effect size `r` (`0.638`, large)**, and **1,000-resample bootstrap 95% CI (`[1.9787, 2.0554]`)** across 3 sensitivity subsets (incl. one-order-per-customer!).
- **p-value Precision:** Reported **`p < 0.001`** rather than float64 underflow `p = 0.0`.
- **Resolving `2.566` vs. `2.2718`:** Proved exact-timestamp vs. midnight-`00:00:00` calendar-date SLA caused `1,291` same-day-delivered review rows (`mean = 4.0333`) to shift back to On-Time!
- **Disciplined Phrasing:** *"Delivery delays are associated with lower customer satisfaction"* — never causal claims.

## 9. Validation Methodology
- Incremental validation at every phase: SHA-256 raw manifest (`9` files) → Phase 3 (`47/47` checks + byte-identical reproducibility) → Phase 4 (`8` rolled-back constraint tests) → Phase 5 (`38/38` checks + idempotency) → Phase 6 (`30/30` checks + `EXPLAIN ANALYZE` timings) → Phase 7 (`16/16` checks) → Phase 8 (static TMDL DAG/schema check + live 10-block DAX Query View validation) + Python unit test suite.
