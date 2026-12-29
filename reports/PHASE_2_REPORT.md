# CommerceIQ — Phase 2 Completion Report: Data Profiling & Exploratory Data Analysis

**Date:** `2026-12-28`  
**Project Root:** `<PROJECT_ROOT>`  
**Phase Status:** **PHASE 2 COMPLETED — READY FOR PHASE 3**

---

## A. Executive Summary

Phase 2 performed comprehensive, reproducible, read-only data profiling and exploratory data analysis across all **9 official Olist CSV files**. Every assumption carried forward from Phases 0 and 1 was empirically tested against the actual raw files without altering a single byte in `data/raw/`.

**Headline Discoveries:**
- **Raw Integrity Confirmed:** All 9 raw CSVs match the Phase 1 SHA-256 baseline (`docs/DATASET_MANIFEST.csv`) with zero modifications and zero unexpected files.
- **Temporal Window Reality:** Across the 26-month span (`2016-09` to `2018-10`), **`2016-11` is completely missing**, 6 months are incomplete/sparse boundaries (`2018-09` and `2018-10` have **0 delivered orders**), and **19 continuous complete months (`2017-02` to `2018-08`)** provide 100% active-day coverage—supporting **7 clean YoY-comparable months (Feb–Aug)**.
- **Fan-Out Proof:** A naive join (`orders × order_items × payments × reviews`) inflates **row count by `+19.81%`**, **merchandise price by `+5.02%` (`+R$682,055.95`)**, **freight by `+5.25%`**, and **recorded payment value by `+28.55%` (`+R$4,570,791.89`)**.
- **Low Repeat Behavior & Basket Sparsity:** Delivered repeat-purchase rate is **`3.00%`** (`2,801` of `93,358` unique customers), with **`29.55%`** of repeat transitions occurring on the same day. Average Month-1 cohort retention is **`0.48%`**. Only **`0.80%`** of orders contain ≥2 distinct categories. Consequently, **conventional 5×5×5 RFM and Market Basket association-rule mining are not justified** without modification/exclusion.
- **Operational & Reconciliation Clarity:** **`98.84%`** of all orders reconcile exactly (`|Payment − Gross| < R$0.01`). Delivered GMV equals **`R$13,221,498.11`** (excl. freight, `96,478` delivered orders, AOV `R$137.04`). Late deliveries show a substantially lower average review score (`2.57` vs. `4.29`, Spearman `r = -0.1757`)—reported strictly as **association, not causation**.
- **26 Data Quality Issues Cataloged:** Logged in `reports/phase_2/DATA_QUALITY_ISSUES.csv` (`2` Critical, `4` High, `8` Medium, `8` Low, `4` Valid business exceptions).

---

## B. Phase 1 Verification Status

- **Root cause of Phase 1 exit code 1 investigated & resolved:**
  - `scripts/verify_raw_data.py` itself succeeded (`exit code 0`) in Phase 1; the non-zero exit came from **PowerShell 5.1 inline string quoting** (`python -c "..."`) misinterpreting `csv=` inside escaped double quotes.
  - Additionally, `scripts/verify_raw_data.py` was upgraded with UTF-8 stdout reconfiguration (`sys.stdout.reconfigure(encoding="utf-8")`), `--output-json` direct UTF-8 file export, `--quiet` summary output, and non-destructive baseline SHA-256 comparison (baseline manifest is **no longer overwritten** unless `--write-manifest` is explicitly passed).
- **Re-verification result:** `overall_ok=True`, `all_files_verified=True`, `manifest_overwritten=False`, `baseline_all_matched=True` across all **9 files**, exit code **`0`** (logged in `reports/phase_2/summaries/phase1_integrity_recheck.json`).
- **Environment Prepared:** Created isolated project virtual environment `.venv/` using Python `3.13.7` (`--system-site-packages`) and installed only `seaborn 0.13.2`. Documented versions: `pandas 3.0.3`, `numpy 2.4.4`, `matplotlib 3.11.1`, `seaborn 0.13.2`, `scipy 1.18.0`, `jupyter 1.1.1`, `notebook 7.6.1`, `nbconvert 7.17.1`, `nbformat 5.11.0`, `ipykernel 7.3.0`.
- **Cryptographic note:** SHA-256 confirms local files are identical to the Phase 1 baseline recorded at acquisition (`docs/DATASET_MANIFEST.csv`). Because Kaggle's public API provides byte sizes rather than published SHA-256 digests, local checksums establish post-acquisition immutability rather than independent publisher-side cryptographic signing.

---

## C. Dataset Profiling Summary

Full column-level stats (dtype, nulls, distincts, min/max/mean/median/percentiles, top categories) saved in `reports/phase_2/summaries/column_profile.csv` and `dataset_summary.csv`:

| Dataset | Rows | Columns | Total Cells | Null Cells | Null % | Exact Dupes | Memory (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `orders` | 99,441 | 8 | 795,528 | 4,908 | 0.62% | 0 | 24.66 |
| `customers` | 99,441 | 5 | 497,205 | 0 | 0.00% | 0 | 30.95 |
| `order_items` | 112,650 | 7 | 788,550 | 0 | 0.00% | 0 | 29.54 |
| `payments` | 103,886 | 5 | 519,430 | 0 | 0.00% | 0 | 16.23 |
| `reviews` | 99,224 | 7 | 694,568 | 145,903 | 21.01% | 0 | 27.77 |
| `products` | 32,951 | 9 | 296,559 | 2,448 | 0.83% | 0 | 6.30 |
| `sellers` | 3,095 | 4 | 12,380 | 0 | 0.00% | 0 | 0.72 |
| `geolocation` | 1,000,163 | 5 | 5,000,815 | 0 | 0.00% | 261,831 | 174.14 |
| `translation` | 71 | 2 | 142 | 0 | 0.00% | 0 | 0.01 |

*(Note: `reviews` nulls are solely optional Portuguese comment titles [`87,656`] and messages [`58,247`]; `review_score` has `0` nulls. `orders` nulls are concentrated in lifecycle timestamps for non-delivered statuses.)*

---

## D. Exploratory Analysis Findings

### 1. Orders & Lifecycle Status (`olist_orders_dataset.csv`)
- **Status breakdown:** `delivered`: `96,478` (**97.02%**), `shipped`: `1,107` (1.11%), `canceled`: `625` (**0.63%**), `unavailable`: `609` (**0.61%**), `invoiced`: `314` (0.32%), `processing`: `301` (0.30%), `created`: `5` (0.01%), `approved`: `2` (<0.01%). Combined canceled + unavailable = **`1.24%`** (reported separately!).
- **Missing timestamps by status:** Legitimate lifecycle gaps account for almost all nulls (`shipped` missing `1,107` delivered dates; `unavailable`/`invoiced`/`processing` missing carrier & delivery dates). Only **`8` delivered orders** lack `order_delivered_customer_date`, **`2`** lack `carrier_date`, and **`14`** lack `approved_at`. **`6` canceled orders** carry a `delivered_customer_date`.
- **Chronological anomalies:** `approved_before_purchase = 0`, `delivery_before_purchase = 0`, `estimated_before_purchase = 0`, **`carrier_before_approved = 1,359`**, `carrier_before_purchase = 166`, and `delivery_before_carrier = 23`.
- **Durations (delivered):** Median approval = `0.34 h` (mean `10.28 h`); median dispatch = `1.82 d` (mean `2.80 d`); median carrier transit = `7.10 d` (mean `9.33 d`); median total delivery = **`10.22 d`** (mean `12.56 d`, P95 `29.27 d`, P99 `46.05 d`, max `209.63 d`; `306` orders > 60 days).
- **Late delivery definition sensitivity:** Because `order_estimated_delivery_date` is always stored at midnight (`00:00:00`), exact-timestamp comparison marks **`7,826` (`8.11%`)** orders late vs. **`6,534` (`6.77%`)** under date-only comparison.

### 2. Temporal Coverage & Sales (Delivered GMV, BRL, Excl. Freight)
- **Overall delivered headline figures:** `96,478` delivered orders | **`R$13,221,498.11`** GMV | **`R$2,198,275.64`** freight | **`R$15,419,773.75`** gross order value | **`R$137.04`** AOV (GMV/delivered order).
- **Calendar completeness audit:**
  - `2016-09`: `4` orders (`4/30` days = `13.3%`), `2016-10`: `324` (`10/31` = `32.3%`), **`2016-11`: MISSING (`0` orders)**, `2016-12`: `1` (`1/31` = `3.2%`).
  - `2017-01`: `800` orders (`27/31` = `87.1%`, starts Jan 5).
  - **`2017-02` through `2018-08`: `19` consecutive complete months (`100.0%` active days).**
  - `2018-09`: `16` orders (`11/30` = `36.7%`, **`0` delivered**), `2018-10`: `4` (`4/31` = `12.9%`, **`0` delivered**).
- **Peak & Growth Windows:** Peak month = `2017-11` (`7,544` orders / `R$987,765.37` GMV, consistent with Black Friday). Yearly totals: `2016` (`3` active months, `R$40,470.98`), `2017` (`12` months, `R$5,962,902.01`), `2018` (`10` months, `R$7,218,125.12`). **Clean YoY comparisons are valid only for Feb–Aug (`02`–`08`).**
- **Weekly/Hourly pattern:** Weekdays outperform weekends (Mon `16,196` peak → Sat `10,887` low); hourly peak spans `10:00–22:00`.

### 3. Customers & Persistent Identifiers
- `customer_id`: `99,441` distinct (1:1 with orders) vs. `customer_unique_id`: **`96,096`** distinct (`93,358` with ≥1 delivered order).
- **All-order repeat rate:** `2,997` of `96,096` = **`3.12%`** (`93,099` one-time).
- **Delivered repeat rate:** `2,801` of `93,358` = **`3.00%`** (`90,557` one-time).
- **Inter-purchase timing (delivered):** `3,120` repeat transitions; **`29.55%` occur on the same day (`< 1 day`)**; median `29.46` days; mean `79.15` days; max `608.98` days.
- **Location drift:** Among `2,997` multi-order unique customers, **`250`** used multiple zip prefixes, **`122`** multiple cities, and **`39`** multiple states—directly impacting Phase 4 `dim_customers` design.
- **Observed spend (delivered GMV, BRL):** median `R$89.73`, mean `R$141.62`, P90 `R$279.99`, P99 `R$1,004.99`, max `R$13,440.00`. Top 1% of buyers = `11.46%` GMV; top 10% = `41.10%`; top 20% = `56.62%`.

### 4. Products, Categories & Pareto
- **Products:** `32,951` products across `73` non-null Portuguese categories (`71` in translation table).
- **Null category (`610` products):** `1,537` delivered items, `1,392` delivered orders, **`R$170,726.63` (`1.29%` of delivered GMV)**.
- **2 Unmapped Portuguese categories:** `pc_gamer` (`3` products, `7` orders, `R$1,306.95`) and `portateis_cozinha_e_preparadores_de_alimentos` (`10` products, `13` orders, `R$3,933.63`) — combined `R$5,240.58`.
- **Dimensions:** `2` products missing weight/length/height/width; `4` products with `product_weight_g <= 0`.
- **Price & freight (all `112,650` items):** Price median `R$74.99` (mean `R$120.65`, P99 `R$890.00`, max `R$6,735.00`, `0` non-positive). Freight median `R$16.26` (mean `R$19.99`, max `R$409.68`, `383` free-freight items).
- **Pareto concentration:** Top **5** categories = `39.83%` GMV; top **8** = ~`50%`; top **10** = `62.43%`; top **18** of 74 = **`~80%`**; top **26** = ~`90%`. Leaders: `health_beauty` (`R$1.23M`, `9.33%`), `watches_gifts` (`R$1.17M`, `8.82%`), `bed_bath_table` (`R$1.02M`, `7.74%`).

### 5. Payments (`olist_order_payments_dataset.csv`)
- `credit_card`: **`78.34%`** of recorded payment value (`R$12.54M`, avg `3.51` installments), `boleto`: **`17.92%`** (`R$2.87M`), `voucher`: `2.37%` (`R$0.38M`), `debit_card`: `1.36%` (`R$0.22M`), `not_defined`: `3` rows (`R$0.00`).
- **Split payments:** `2,961` orders use >1 payment record (max `29` records on one order).
- **Edge cases:** `9` zero-value payment rows (`6` voucher, `3` not_defined), `0` negative rows, `2` zero-installment rows.

### 6. Geolocation, Sellers & Regional Patterns
- **Geolocation noise:** `1,000,163` rows with **`261,831` exact duplicates (`26.18%`)**, leaving `738,332` rows across `19,015` distinct zip prefixes (median `29`, max `1,146` rows/prefix).
- **Leading zeros:** `4,354` geo, `3,869` customer, and `831` seller zip prefixes start with `'0'` (stripped if read as integers!).
- **Text/conflict noise:** `8,011` raw geo city strings collapse to `5,966` after ASCII/case normalization; `8,556` zip prefixes have >1 raw city variant (`548` even after normalization); `8` zip prefixes span multiple states; `31` rows fall outside Brazil's bounding box.
- **Missing lookup coverage:** `157` customer zip prefixes (`278` rows) and `7` seller zip prefixes (`7` rows) are absent from `geolocation`.
- **Seller concentration & geography:** `3,095` sellers (`2,970` with delivered orders) in **23** states (`SP` holds `1,849` = `59.7%`!). Four customer states (`AL`, `AP`, `RR`, `TO`) have **0** local sellers. Top **1%** sellers = `25.51%` GMV; top **5%** = `52.94%`; top **20%** = **`82.29%`**.
- **Regional delivery disparity:** `SP` averages **`8.76`** delivery days (`5.89%` late) vs. `AL` (`24.54` days, **`23.93%`** late) and `RR` (`29.39` days, `12.20%` late). Freight equals **`16.63%`** of delivered GMV overall, and exceeds item price on **`4,008` (`3.64%`)** delivered items.
- **`2020` `shipping_limit_date` Anomaly Resolved:** All **`4`** records `>= 2019-01-01` belong to **one single seller (`7a241947449cc45dbfda4f9d0798d9d0`)** across 3 orders placed in March–May 2017 (`c2bb89b5...` items 1 & 2 delivered `2017-06-09`, `13bdf405...` canceled, `9c94a4ea...` shipped)—each shifted by **`1,052–1,056` days** (~3 years!). `12` total rows exceed a 60-day purchase-to-limit gap. Flagging these prevents distortion of seller dispatch SLAs.

### 7. Reviews & Satisfaction (`olist_order_reviews_dataset.csv`)
- `99,224` rows, **`98,410`** distinct `review_id`s, **`98,673`** distinct `order_id`s; **composite `(review_id, order_id)` is 100% unique**.
- `789` `review_id`s span multiple orders (`1,603` rows); `547` orders have multiple reviews (`1,098` rows).
- **Coverage:** `99.23%` of all orders (`99.33%` of delivered orders; `646` delivered orders unreviewed). Average score = `4.086` (`delivered`: `4.156`, `canceled`: `1.811`, `unavailable`: `1.531`, `processing`: `1.277`).
- **Survey timing:** `0` answers precede creation; `74` creations precede purchase; **`8,319` delivered-order reviews** were created **before actual delivery** (triggered when estimated delivery date arrived).
- **On-Time vs. Late (Association Only, NOT Causation):** On-time/early delivered (`88,653` review rows): mean **`4.294`**, 1-star `6.60%`, 5-star `62.43%`. Late delivered (`7,700` review rows): mean **`2.566`**, 1-star **`46.16%`**, 5-star `22.22%`. Spearman `r = -0.1757` (`p < 1e-300`; dedup latest review per order `r = -0.1759`); Mann-Whitney U = `530,208,489` (`p < 1e-300`).

---

## E. Data Quality Issues

Complete 26-issue register saved at [`reports/phase_2/DATA_QUALITY_ISSUES.csv`](phase_2/DATA_QUALITY_ISSUES.csv):
- **Critical (`2`):** `DQ-002` (non-unique geolocation zip prefix, `719,317` extra non-exact-dup rows), `DQ-007` (`customer_id` vs. `customer_unique_id`, `3,345` order-to-buyer delta).
- **High (`4`):** `DQ-001` (`261,831` exact geo duplicates), `DQ-005` (`4,700` customer+seller leading-zero zip prefixes), `DQ-008` (`1,149` orders in partial/sparse boundary months + missing `2016-11`), `DQ-019` (`2,701` rows in shared-`review_id` / multi-review-`order_id` overlap).
- **Medium (`8`):** `DQ-003` (`31` out-of-Brazil coords), `DQ-004` (`8,556` multi-city zips), `DQ-009` (`8` delivered missing delivery date), `DQ-010` (`1,382` inverted timestamps), `DQ-013` (`4` year-2020 shipping limits), `DQ-015` (`610` null-category products / `1.29%` GMV), `DQ-022` (`260` orders with `|Pay − Gross| > R$0.05`), `DQ-026` (`250` persistent buyers with multiple zip prefixes).
- **Low (`8`):** `DQ-006` (`285` unmatched geo rows), `DQ-012` (`306` >60d deliveries), `DQ-014` (`lenght` typos), `DQ-016` (`13` unmapped-category products), `DQ-017` (translation UTF-8 BOM), `DQ-018` (`12` null/zero dims/weights), `DQ-021` (`14` payment edge-case rows), `DQ-024` (`1` delivered order without payment).
- **Valid Business Exceptions (`4`):** `DQ-011` (`2,957` non-delivered missing delivery dates), `DQ-020` (`8,319` pre-delivery review creations), `DQ-023` (`775` no-item orders), `DQ-025` (`768` unreviewed orders).

---

## F. Relationship Validation

Verified in `reports/phase_2/summaries/relationship_validation.csv`:
- **Clean Referential Links (0 orphan keys):** `orders → customers` (`1:1`), `order_items → orders` (`N:1`), `payments → orders` (`N:1`), `reviews → orders` (`N:1`), `order_items → products` (`N:1`), `order_items → sellers` (`N:1`).
- **Expected Partial Links (`LEFT JOIN` required):** `products → translation` (`610` nulls + `2` unmapped categories), `customers → geolocation` (`157` unmatched zip prefixes / `278` rows), `sellers → geolocation` (`7` unmatched zip prefixes / `7` rows).
- **Exact Unmatched Order Audits:**
  - **`775` orders without items:** `unavailable` (`603`), `canceled` (`164`), `created` (`5`), `invoiced` (`2`), `shipped` (`1`) — **0 delivered!**
  - **`1` order without payment:** `bfbd0f9bdef84302105ad712db648a6c` (`delivered`, `2016-09-15 12:16:38`, gross value `R$143.46`).
  - **`768` orders without reviews:** `delivered` (`646`), `shipped` (`75`), `canceled` (`20`), `unavailable` (`14`), `processing` (`6`), `invoiced` (`5`), `created` (`2`).

**Controlled Naive Join Fan-Out Proof (`naive_join_fanout_demo.csv`):**

| Metric | True Single-Grain Value | Naive Joined Value | Inflation | Inflation % |
|---|---:|---:|---:|---:|
| Row Count | 99,441 | 119,143 | +19,702 | **+19.81%** |
| Merchandise Price (BRL) | R$13,591,643.70 | R$14,273,699.65 | +R$682,055.95 | **+5.02%** |
| Freight Value (BRL) | R$2,251,909.54 | R$2,370,031.65 | +R$118,122.11 | **+5.25%** |
| Recorded Payment Value (BRL) | R$16,008,872.12 | R$20,579,664.01 | +R$4,570,791.89 | **+28.55%** |
| Distinct `order_id` | 99,441 | 99,441 | 0 | 0.00% |

---

## G. Financial Reconciliation

Order-level reconciliation (aggregating items and payments **separately** to `order_id` before joining):
- **All `99,441` orders:**
  - Exact match (`< R$0.01`): **`98,284` (`98.84%`)**
  - Rounding (`R$0.01–0.05`): `121` (`0.12%`)
  - Minor (`R$0.05–1.00`): `11` (`0.01%`)
  - Moderate (`R$1.00–10.00`): `151` (`0.15%`)
  - Large (`> R$10.00`): `98` (`0.10%`)
  - Missing items only: `775` (`0.78%`) | Missing payments only: `1` (`0.001%`)
- **Direction (`both_present`, `n = 98,665`):** `241` orders have `payment > gross + R$0.05` vs. `19` orders with `payment < gross - R$0.05` (max `|diff| = R$182.81`).
- **Why total Payment > Gross by `R$165,318.88`:** Almost the entire gap comes from **`775` no-item non-delivered orders** carrying payments (`unavailable`: `R$126,479.51` paid vs. `R$2,140.49` gross; `canceled`: `R$143,255.60` vs. `R$105,885.72`; `created`: `R$688.10` vs. `R$0.00`).
- **Delivered orders (`96,478`):** `sum_gross = R$15,419,773.75` vs. `sum_payment = R$15,422,461.77` (net diff `R$2,688.02` overall; `R$2,831.48` among the `96,477` orders with payments, reflecting the `R$143.46` unpaid `2016-09-15` order).

---

## H. Customer Retention and Advanced Analytics Feasibility

- **RFM Analysis:** `97.00%` of delivered customers have `Frequency = 1`. Using a reference date of **`2018-10-18`** (max purchase + 1 day), standard 5×5×5 quantile RFM scoring collapses on Frequency. **Recommendation:** Proceed with **simplified segmentation** (*One-Time vs. Repeat* × *Observed Spend Tier* × *Snapshot Recency Band*), never labeling inactive buyers "confirmed churned."
- **Cohort Retention:** Average Month-1 retention across complete cohorts (`2017-01` to `2018-07`) is **`0.476%`** (max **`0.716%`**). Keep cohort matrix only as a **concise diagnostic visual** showing raw counts alongside % to honestly illustrate one-off marketplace behavior.
- **Market Basket Analysis:** `90.06%` single-item orders; only `3.28%` multi-distinct-product; only **`0.80%` (`786` orders)** multi-distinct-category (top pair = `70` orders). **Recommendation: Exclude** full association-rule mining (mention simple multi-item rate as a single metric).
- **Forecasting (Optional Phase 9):** Only **`19` complete continuous months (`2017-02` to `2018-08`)** exist—less than two full annual seasonal cycles. **Annual SARIMA is underpowered**; only short-horizon weekly/monthly **ETS or naive/seasonal-naive baseline benchmarks** (Phase 9) should be attempted if approved.

---

## I. Recommended Cleaning Rules

Full specification documented in [`docs/CLEANING_RULES_PROPOSAL.md`](../docs/CLEANING_RULES_PROPOSAL.md) (`CLN-01` to `CLN-19`, **not implemented yet**), covering UTF-8 BOM handling, 5-char zero-padded zip codes, `lenght` typo renaming, geolocation dedup/outlier filtering/median aggregation, lifecycle & date-completeness flags, date-only late-delivery standardization, `unknown` + 2 manual category mappings, `2020` shipping-limit flagging, non-destructive payment/review retention, and composite `(review_id, order_id)` keying.

---

## J. Implications for Database Design (Phase 4 Preview)

1. **Constellation (Multi-Fact Star) Schema is Mandatory:** Separate `fact_orders` (`order_id`), `fact_order_items` (`order_id`, `order_item_id`), `fact_payments` (`order_id`, `payment_sequential`), and `fact_reviews` (`review_id`, `order_id`). Never merge child facts into one table.
2. **`dim_geography` Grain:** Strictly 1 row per 5-character zero-padded `zip_code_prefix` (`19,015` geo + `164` unmatched customer/seller prefixes retained with `NULL` coords + IBGE 5 macro-regions).
3. **`dim_customers` Grain Decision (for Phase 4):** Because `250` persistent customers changed zip codes across orders (`39` changed state), store **order-time geography** via `order_zip_code_prefix` FK on `fact_orders` and key `dim_customers` on **`customer_unique_id`** (with latest-order geography & cohort attributes) — OR keep `customer_id` bridge cleanly separated.
4. **`dim_date` Completeness Flags:** Embed `is_complete_month` (`2017-02` to `2018-08`) and `is_yoy_comparable` (`Feb–Aug 2017/2018`) directly in `dim_date` so BI dashboards and SQL views never accidentally plot truncated boundary months in growth calculations.
5. **Preserve Operational Flags on Facts:** Store `is_delivered_valid_ts`, `has_chronology_anomaly`, `is_shipping_limit_outlier`, `is_late_date_only`, `is_late_exact_ts`, `is_shared_review_id`, and `is_multi_review_order` for transparent KPI governance.

---

## K. Final Feature Feasibility Matrix

| Feature | Supporting Evidence | Feasibility | Decision | Reason |
|---|---|---|---|---|
| **Executive KPIs** | `96,478` delivered orders, `R$13.22M` GMV, `98.84%` recon | High | **Proceed** | Core data clean, complete & reconciled |
| **Sales Growth** | `19` complete months (`2017-02..2018-08`); `7` YoY months | High | **Proceed with modifications** | Restrict MoM to complete months & YoY to Feb–Aug |
| **Customer Segmentation** | `93,358` delivered buyers; strong spend skew (top 10% = 41.1%) | Medium | **Proceed with modifications** | Use value/recency/repeat-flag tiers; no churn labels |
| **RFM Analysis** | `97.00%` of delivered buyers have `Frequency = 1` | Low–Med | **Proceed with modifications** | Drop 5-tier F-scoring; use simplified R×M + Repeat flag |
| **Cohort Retention** | Avg Month-1 retention `0.48%` (max `0.72%`) | Low | **Proceed with modifications** | Show compact diagnostic table with raw counts + % |
| **Market Basket Analysis** | Only `0.80%` (`786` orders) have ≥2 distinct categories | Very Low | **Exclude** | Insufficient co-occurrence signal for Apriori rules |
| **Product Analytics** | `74` category labels, top `18` = ~80% GMV, `1.29%` null cat | High | **Proceed** | Keep `unknown` & 2 mapped categories; no SKU names |
| **Regional Analytics** | 27 customer / 23 seller states, `19,015` zip prefixes | High | **Proceed** | Aggregate `dim_geography` + keep unmatched zips |
| **Seller Analytics** | `2,970` active sellers, top 5% = 52.9% GMV, 4 bad 2020 dates | High | **Proceed** | Flag 2020 shipping-limit rows; note multi-seller orders |
| **Delivery Analytics** | `96,470` dated deliveries, `6.77%`–`8.11%` late, rev corr `-0.176` | High | **Proceed** | Standardize date-only vs. exact-ts; correlation ≠ causation |
| **Forecasting (Phase 9)** | Only `19` continuous complete months (<2 annual cycles) | Low–Med | **Defer** | Optional ETS/naive benchmark only if approved later |

---

## L. Files Created or Modified

| File | Action | Purpose |
|---|---|---|
| `scripts/verify_raw_data.py` | Modified | Added non-destructive baseline SHA-256 comparison, `--output-json`, `--quiet`, UTF-8 stdout safety |
| `scripts/profile_raw_data.py` | Created | Reusable read-only profiling, reconciliation, stats, issue register & 14-figure generator |
| `notebooks/01_data_profiling_and_eda.ipynb` | Created & Executed | Reproducible EDA notebook reusing scripts & embedding all 14 figures |
| `reports/phase_2/figures/*.png` (14 files) | Created | Exploratory visualizations covering missingness, statuses, trends, Pareto, payments, reviews, regions & reconciliation |
| `reports/phase_2/summaries/*` (18 CSV + 2 JSON) | Created | Machine-readable aggregated profiling, reconciliation & verification outputs |
| `reports/phase_2/DATA_QUALITY_ISSUES.csv` | Created | Complete 26-issue register |
| `docs/CLEANING_RULES_PROPOSAL.md` | Created | Phase 3 cleaning & standardization blueprint (`CLN-01`..`CLN-19`) |
| `reports/PHASE_2_REPORT.md` | Created | This comprehensive Phase 2 report |

---

## M. Validation Results

- **Profiling script executed cleanly:** `scripts/profile_raw_data.py` exited with code **`0`**.
- **Notebook executed end-to-end:** `notebooks/01_data_profiling_and_eda.ipynb` executed via `nbconvert --execute --inplace` with zero errors.
- **Reproducible counts:** All table counts, sums, and percentages trace directly to `reports/phase_2/summaries/` CSV/JSON artifacts.
- **Raw checksums unchanged:** `scripts/verify_raw_data.py --quiet` confirmed all 9 raw files match `docs/DATASET_MANIFEST.csv` (exit code `0`, `manifest_overwritten=False`).
- **No permanent transformations:** `data/raw/` untouched; no cleaning, database, ETL, or Power BI files created.
- **Visual inspection:** Spot-checked exported charts (`08_category_pareto.png` footnote spacing fixed and re-rendered cleanly; `12_review_ontime_vs_late.png` and `14_payment_reconciliation_discrepancies.png` verified legible).

---

## N. Recommendations for Phase 3 (Data Cleaning & Preprocessing)

Prioritized implementation sequence once approved:
1. **P0 — Critical Grain & Key Foundations:** `CLN-01` (`utf-8-sig`), `CLN-02` (5-char zero-padded zip strings), `CLN-05..09` (geolocation exact dedup → Brazil bounds filter → ASCII city normalization → 1-row-per-zip median aggregation → `unknown` fallback), `CLN-14` (`customer_id` vs. `customer_unique_id` assertions).
2. **P1 — Governance & Date/Order Flags:** `CLN-10..13` (preserve all orders, add `is_delivered_valid_ts`, `has_chronology_anomaly`, `is_delivery_outlier_gt_60d`, `is_complete_month`, `is_yoy_comparable`, and late-delivery date-only/exact-ts flags).
3. **P2 — Catalog, Item, Payment & Review Hygiene:** `CLN-03` (`length` rename), `CLN-15..16` (unknown + 2 mapped categories + zero-weight handling), `CLN-17` (flag `2020` / `>60d` shipping limits), `CLN-18` (flag payment edge cases without altering values), `CLN-19` (composite `(review_id, order_id)` keying + flags).
4. **P3 — Incremental Validation:** Write automated Phase 3 cleaning QA report confirming **before/after row counts, GMV sums (`R$13,221,498.11` delivered unchanged!), zero silent drops, and raw SHA-256 unchanged.**

---

## O. Final Status

**PHASE 2 COMPLETED — READY FOR PHASE 3**
