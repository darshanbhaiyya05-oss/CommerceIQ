# CommerceIQ — Phase 7 Completion Report: Advanced Business & Customer Analytics

**Date:** `2026-12-28`  
**Project Root:** `<PROJECT_ROOT>`  
**Phase Status:** **PHASE 7 COMPLETED — READY FOR PHASE 8** *(Live execution confirmed: all 9 advanced SQL deployment scripts executed, `16/16` live validation checks passed, transaction committed, `12` figures generated, aggregated summaries exported, non-parametric statistical tests executed, exit code `0`.)*

---

## A. Executive Summary

Phase 7 extended the validated Phase 6 warehouse and analytics layer (`30/30` live checks passed) with **11 advanced `analytics.*` views**, automated validation, statistical hypothesis testing, and presentation-support visualizations.

- **Execution Evidence (User-Confirmed Live Run):** All 9 view-deployment scripts (`01`–`09`) committed atomically; **`16/16` checks passed (`0` failed)** in [`reports/phase_7/VALIDATION_RESULTS.json`](phase_7/VALIDATION_RESULTS.json); **12 figures** written under `reports/phase_7/figures/`; exit code `0`.
- **Static Quality Tests:** `8/8` unit & SQL audit tests passed in [`tests/test_advanced_analytics.py`](../tests/test_advanced_analytics.py).
- **Phase 6 Baseline Integrity:** Confirmed unchanged pre- and post-deployment (`99,441` total orders; `R$13,221,498.11` delivered merchandise GMV).

---

## B. Live Analytical Results

### 1. Modified RFM-Inspired Customer Segmentation (`analytics.v_customer_segment_summary`)
*Fixed historical snapshot date: **`2018-10-18`** (never `CURRENT_DATE`). Zero churn labels applied.*

| Priority | Segment | Customers | Cust. % | GMV (BRL) | GMV % | Avg Spend | Median Spend | Avg Orders | Median Recency (d) |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | Repeat High-Spend | 952 | 1.02% | 476,596.76 | 3.60% | 500.63 | 380.29 | 2.235 | 239.5 |
| 2 | Other Repeat Buyers | 1,849 | 1.98% | 251,811.99 | 1.90% | 136.19 | 132.31 | 2.051 | 254.0 |
| 3 | Recent High-Spend One-Time | 2,857 | 3.06% | 1,593,896.34 | 12.06% | 557.89 | 390.00 | 1.000 | 119.0 |
| 4 | Recent Regular One-Time | 23,444 | 25.11% | 2,090,106.91 | 15.81% | 89.15 | 78.00 | 1.000 | 115.0 |
| 5 | Older High-Spend One-Time | 7,175 | 7.69% | 3,801,406.18 | 28.75% | 529.81 | 380.00 | 1.000 | 335.0 |
| 6 | Older Regular One-Time | 57,081 | 61.14% | 5,007,679.93 | 37.88% | 87.73 | 74.90 | 1.000 | 328.0 |
| — | **Total Delivered Customers** | **93,358** | **100.00%** | **13,221,498.11** | **100.00%** | — | — | — | — |

### 2. Repeat Purchase Diagnostics (`analytics.v_repeat_purchase_summary`)
- **Single-order delivered customers:** `90,557` (`97.000%`).
- **Repeat by `order_id`:** `2,801` (**`3.000%`**); avg observed spend `R$260.05` vs. `R$137.96` one-time.
- **Repeat by distinct calendar day:** `2,015` (**`2.158%`**) — **`786`** repeat customers bought **only** on the same calendar day (`922` / `3,120` transitions = **`29.55%`** same-day).
- **Inter-purchase gap (all transitions):** median **`29.46` days**, mean **`79.15` days**.

### 3. Cohort Retention Diagnostics (`analytics.v_customer_cohort_retention`)
- **`19` complete cohorts (`2017-02` to `2018-08`)**, **`190` valid cells**, **`0` right-censored future cells** (`> 2018-08-01`). All `19` Month-0 rows = **`100.000%`**.
- **Average retention:** M+1 **`0.487%`** (weighted **`0.485%`**, range `0.184%`–`0.716%`), M+2 **`0.340%`**, M+3 **`0.257%`**, M+6 **`0.249%`**, M+12 **`0.146%`**.
- **Largest cohorts:** `2017-11` (`7,060`), `2018-01` (`6,842`), `2018-03` (`6,774`).

### 4. Product Concentration & YoY Category Growth (`Feb–Aug 2017` vs. `Feb–Aug 2018`)
- **Pareto (`PRODUCT_CONCENTRATION.csv`):** **`18` of `74`** categories (`24.32%`) generate **`80%`** of GMV (`26` reach `90%`); **`8,352` of `32,216`** sold products (`25.93%`) generate `80%` (`14,239` reach `90%`).
- **Comparable YoY window total:** `R$2,881,657.77` (`Feb–Aug 2017`) → `R$6,293,480.12` (`Feb–Aug 2018`), **`+R$3,411,822.35`**. Tiny `<R$1,000` 2017 baselines suppressed (`0` leaks).
- **Top 5 absolute BRL growers:** `health_beauty` (`+R$453,163.64`, `+196.04%`, `13.28%` of total growth), `watches_gifts` (`+R$421,282.62`, `+218.22%`, `12.35%`), `housewares` (`+R$229,669.76`, `+184.17%`), `sports_leisure` (`+R$223,481.24`, `+107.70%`), `bed_bath_table` (`+R$206,310.26`, `+82.31%`).

### 5. Regional Diagnostics (`analytics.v_regional_diagnostics`)
| Macro-Region | Orders | Delivered | Delivered GMV (BRL) | Freight % | Canceled % | Unavail. % | Late % | Avg Days | Sellers | YoY GMV % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Southeast | 68,266 | 66,200 | 8,648,409.57 | 15.18% | 0.71% | 0.65% | 6.12% | 10.75 | 2,287 | +127.83% |
| South | 14,148 | 13,814 | 1,901,973.11 | 17.68% | 0.47% | 0.58% | 5.90% | 14.03 | 668 | +111.71% |
| Northeast | 9,394 | 9,044 | 1,497,083.78 | 21.74% | 0.43% | 0.52% | 12.72% | 20.01 | 56 | +99.33% |
| Central-West | 5,782 | 5,624 | 846,956.70 | 17.59% | 0.42% | 0.50% | 6.53% | 15.02 | 79 | +108.30% |
| North | 1,851 | 1,796 | 327,074.95 | 22.71% | 0.49% | 0.43% | 8.57% | 22.59 | 5 | +52.67% |

### 6. Seller Scorecard (`analytics.v_seller_scorecard`)
- **Top 50 sellers** generate **`R$4,390,056.74`** (**`33.20%`** of total delivered GMV).
- #1 seller (`4869f7a5dfa277a7dca6462dcf3b52b2`, Guariba/SP): `R$226,987.93` GMV (`1.72%`), `1,124` delivered orders, `1,111` single-seller SLA-eligible, `10.62%` late, avg review `4.178`. All seller SLA & review metrics strictly use **single-seller orders (`n >= 30` flag)**.

### 7. Delivery Timeliness vs. Review Score (`STATISTICAL_RESULTS.json`)
*Statistical **association only** — not proven causation. **Delivery delays are associated with lower customer satisfaction.***

| Subset | On-Time n | On-Time Mean | Late n | Late Mean | Mean Diff | Bootstrap 95% CI | Spearman ρ | Rank-Biserial `r` |
|---|---:|---:|---:|---:|---:|---|---:|---:|
| **Primary (all eligible reviewed orders)** | 89,443 | **4.2906** | 6,381 | **2.2718** | **2.0188** | `[1.9787, 2.0554]` | -0.1762 | 0.6380 |
| Excl. shared & multi-review orders | 88,143 | 4.2948 | 6,287 | 2.2725 | 2.0223 | `[1.9834, 2.0608]` | -0.1769 | 0.6390 |
| One order per `customer_unique_id` | 86,531 | 4.2886 | 6,216 | 2.2687 | 2.0198 | `[1.9754, 2.0575]` | -0.1768 | 0.6382 |

> **p-value Precision Note:** `scipy` returned `0.0` due to IEEE 754 float64 underflow — report **`p < 0.001`** (never literal `p = 0` certainty).  
> **Reconciliation vs. Phase 2 (`2.566` late mean):** Verified 100% due to **SLA rule standardization** — Phase 2 used exact-timestamp (`delivered_ts > estimated_ts`, flagging `7,700` review rows), whereas `order_estimated_delivery_date` is midnight `00:00:00`. Under the approved **calendar-date SLA**, **`1,291` review rows (`1,280` orders)** arriving *on the promised calendar day* (`mean = 4.0333`, `50.43%` 5-star) move back to On-Time, leaving `6,409` genuinely late review rows (`mean = 2.2710` record / `2.2718` order-weighted).

---

## C. Validation Results (`16/16` Passed — `VALIDATION_RESULTS.json`)

All 16 automated live checks passed (`overall_passed: true`, `tests_failed: 0`): Phase 6 baseline unchanged pre/post (`99,441` orders, `R$13,221,498.11` GMV), `v_customer_profile` = `93,358`, repeat = `2,801`, segment sum & GMV reconciled, all `19` Month-0 rows = `100%`, `0` future cohort cells, seller & regional GMV reconciled, `18` Pareto categories at `80%`, `0` tiny-baseline YoY leaks, `95,824` delivery-review pairs, repeat summary = `2,801`, `0` single-seller subset violations.

---

## D. Generated Artifacts

- **Summaries (`reports/phase_7/`):** `CUSTOMER_SEGMENT_SUMMARY.csv`, `REPEAT_PURCHASE_SUMMARY.csv`, `COHORT_RETENTION.csv`, `CATEGORY_GROWTH.csv`, `PRODUCT_CONCENTRATION.csv`, `REGIONAL_DIAGNOSTICS.csv`, `SELLER_SCORECARD_TOP50.csv`, `DELIVERY_SATISFACTION_SUMMARY.csv`, `STATISTICAL_RESULTS.json`, `VALIDATION_RESULTS.json`.
- **Figures (`reports/phase_7/figures/`):** `01` through `12` PNG charts.
- **SQL (`database/analytics/advanced/`):** `01`–`10` SQL scripts (`11` views).
- **Methodology & Insights:** [`docs/ADVANCED_ANALYTICS_METHODOLOGY.md`](../docs/ADVANCED_ANALYTICS_METHODOLOGY.md), [`reports/BUSINESS_INSIGHTS_REPORT.md`](BUSINESS_INSIGHTS_REPORT.md), [`notebooks/02_advanced_business_analytics.ipynb`](../notebooks/02_advanced_business_analytics.ipynb).

---

## E. Final Status

**PHASE 7 COMPLETED — READY FOR PHASE 8**
