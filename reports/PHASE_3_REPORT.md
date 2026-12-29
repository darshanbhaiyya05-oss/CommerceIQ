# CommerceIQ — Phase 3 Completion Report: Data Cleaning, Preprocessing & Data Quality Validation

**Date:** `2026-12-28`  
**Project Root:** `<PROJECT_ROOT>`  
**Phase Status:** **PHASE 3 COMPLETED — READY FOR PHASE 4**

---

## A. Executive Summary

Phase 3 implemented a modular, deterministic, and fully reproducible Python preprocessing and validation pipeline (`src/preprocessing/`, `scripts/run_preprocessing.py`, `scripts/validate_processed_data.py`, and `tests/test_preprocessing.py`).

- **All 9 raw source CSVs remain untouched** (SHA-256 baseline verified before and after runs).
- **10 validated staging datasets** produced under `data/processed/staging/`, strictly preserving each table's intended grain (plus a separate consolidated `geography_lookup.csv` and a `27`-row rejected-coordinates audit file).
- **Exact `Decimal`/integer-centavo financial preservation:** Zero centavo drift across all raw-vs-staged totals for merchandise (`R$13,591,643.70` all / `R$13,221,498.11` delivered), freight (`R$2,251,909.54` all / `R$2,198,275.64` delivered), and recorded payments (`R$16,008,872.12` all / `R$15,422,461.77` delivered).
- **Validation & Testing:** **`47/47`** automated validation checks passed (`failed=0`), **`9/9`** `unittest` unit and integration tests passed, and **two consecutive full pipeline runs produced byte-identical SHA-256 manifests** across all 10 staging outputs.
- **Ready for Phase 4:** Yes — staging data is clean, traceable, grain-safe, and ready for PostgreSQL dimensional modeling.

---

## B. Cleaning Architecture

```text
data/raw/*.csv  (immutable, SHA-256 checked vs docs/DATASET_MANIFEST.csv)
       │
       ▼
src/preprocessing/common.py       (BOM-safe reads, 5-char zips, ASCII city norm, Decimal cents, logging)
src/preprocessing/config.py       (relative paths, bbox, IBGE regions, manual translations, thresholds)
src/preprocessing/cleaners.py     (10 deterministic cleaners, sorted by PK/composite key)
       │
       ▼
data/processed/staging/*.csv      (10 grain-preserved staging CSVs, gitignored)
reports/phase_3/rejected_geolocation_coordinates.csv   (27 flagged OOB rows)
       │
       ▼
src/preprocessing/validators.py   (reloads CSVs from disk; runs 47 integrity/key/finance/FK/SLA checks)
       │
       ├── reports/phase_3/TRANSFORMATION_LOG.csv
       ├── reports/phase_3/DATA_QUALITY_BEFORE_AFTER.csv
       ├── reports/phase_3/VALIDATION_RESULTS.json
       └── docs/PROCESSED_DATA_MANIFEST.csv
```

Entry points:
- `scripts/run_preprocessing.py` — end-to-end deterministic runner (steps 1–7).
- `scripts/validate_processed_data.py` — standalone disk-reload validator.
- `tests/test_preprocessing.py` — `unittest` suite covering helpers, cleaner edge cases, and integration checks.

---

## C. Dataset-Wise Transformations

Full step-by-step audit trail in `reports/phase_3/TRANSFORMATION_LOG.csv`:

1. **`orders` (`CLN-04`, `CLN-10..13`):** Preserved all `99,441` rows & 8 statuses; parsed 5 timestamp columns (`0` failures); added lifecycle, missing-required-ts, chronological-anomaly (`union = 1,388`; individual overlapping flags retained!), delivery-outlier (`306` >60d), **calendar-date SLA** (`6,534` late of `96,470` eligible; **`pd.NA` for `2,971` ineligible**), exact-timestamp sensitivity flag (`7,826`), and reporting-period flags (`98,292` complete-month orders; `68,890` YoY-comparable).
2. **`customers` (`CLN-02`, `CLN-14`):** Preserved `99,441` rows, both `customer_id` (`99,441`) and `customer_unique_id` (`96,096`), and order-level locations. Padded 5-char zip prefixes (`23,995` leading-zero rows), normalized cities, mapped IBGE macro-regions, added `has_geo_lookup_match` (`278` unmatched rows), and added location-drift flags (`250` multi-zip persistent buyers).
3. **`geolocation` & `geography_lookup` (`CLN-05..09`):** Removed **`261,831` exact duplicates** (`1,000,163` → `738,332` rows); padded 5-char zips; normalized cities (`8,011` → `5,957`); flagged **`27` out-of-Brazil coordinate rows** post exact-dedup (note: 4 of 31 raw OOB rows were exact duplicates removed in Step 1!); built 1-row-per-zip `geography_lookup.csv` (`19,015` geo + **`162` deduplicated fallback rows** from `157` customer & `7` seller missing prefixes — 2 prefixes overlapped!) with median valid coordinates, deterministic mode tie-breaking, conflict flags (`524` city, `8` state), and IBGE regions.
4. **`category_translation` (`CLN-01`, `CLN-15`):** Read with `utf-8-sig` (BOM stripped); kept `71` official rows + appended `2` documented manual mappings (`pc_gamer`, `portateis_cozinha_e_preparadores_de_alimentos`) + `1` `unknown` → `74` rows, tagged via `translation_source`.
5. **`products` (`CLN-03`, `CLN-15`, `CLN-16`):** Fixed `lenght` typos (`product_name_length`, `product_description_length`); `LEFT JOIN`ed clean translations preserving raw category names (`610` null → `Unknown`, `13` manually mapped); **preserved original weight/dimension values** and flagged `is_invalid_weight` (`6` = 4 non-positive + 2 null) and `has_missing_dimension` (`2`).
6. **`sellers` (`CLN-02`, `CLN-07`):** Preserved `3,095` rows; padded 5-char zips (`1,027` leading-zero rows); normalized cities (`611` → `605`); mapped IBGE macro-regions; flagged `7` missing geo lookup matches.
7. **`order_items` (`CLN-17`):** Preserved `112,650` rows, composite `(order_id, order_item_id)`, and exact prices/freight; flagged `4` future `shipping_limit_date` rows (`>= 2019-01-01`) and `12` rows with gap `> 60` days.
8. **`payments` (`CLN-18`):** Preserved `103,886` split rows and exact values; flagged `9` zero-value rows, `0` negative, `2` zero-installment, `3` `not_defined`, and `2,961` split-payment orders.
9. **`reviews` (`CLN-19`):** Preserved `99,224` rows keyed by composite `(review_id, order_id)`; parsed timestamps (`0` failures); flagged `1,603` shared-`review_id` rows, `1,098` multi-review-order rows, `8,319` pre-delivery creations (valid survey trigger), `74` pre-purchase creations, `0` answer-before-creation. No text NLP.

---

## D. Data Quality Issues Resolution (`DQ-001` to `DQ-026`)

| Resolution Category | Issue IDs | Summary |
|---|---|---|
| **Corrected (in staging)** | `DQ-001`, `DQ-002`, `DQ-004`, `DQ-005`, `DQ-014`, `DQ-016`, `DQ-017` | Geo exact dedup & 1-row/zip lookup, city normalization, 5-char zero-padded zips, `lenght` typo fixes, 2 manual category labels, UTF-8 BOM stripped |
| **Flagged (preserved for transparency)** | `DQ-003`, `DQ-008`, `DQ-009`, `DQ-010`, `DQ-012`, `DQ-013`, `DQ-018`, `DQ-021`, `DQ-024`, `DQ-026` | 27 post-dedup OOB coords, partial/missing reporting months, 8 delivered missing dates, 1,388 union chronological anomalies, 306 >60d deliveries, 4/12 shipping-limit outliers, 6 invalid weights / 2 missing dims, payment edge cases, 1 unpaid delivered order, 250 multi-zip repeat customers |
| **Accepted Business Exceptions (preserved)** | `DQ-011`, `DQ-020`, `DQ-022`, `DQ-023`, `DQ-025` | Legitimate non-delivered null timestamps, 8,319 pre-delivery review invites, payment-vs-gross deltas, 775 no-item orders, 768 unreviewed orders |
| **Retained as Unknown / Preserved Identity** | `DQ-006`, `DQ-007`, `DQ-015`, `DQ-019` | 162 fallback zip prefixes (`NULL` coords), dual `customer_id`/`customer_unique_id`, 610 `Unknown` category products, composite `(review_id, order_id)` key |
| **Remaining Unresolved** | *(None blocking)* | `dim_customers` final grain (order-snapshot vs. persistent entity) intentionally deferred to Phase 4 |

---

## E. Before-and-After Results

From `reports/phase_3/DATA_QUALITY_BEFORE_AFTER.csv`:

| Dataset | Raw Rows | Processed Rows | Removed Rows | Raw Cols | Proc. Cols | Added Fields | Raw Nulls | Proc. Nulls | Status |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `orders` | 99,441 | 99,441 | 0 | 8 | 27 | 19 | 4,908 | 13,815* | VERIFIED |
| `customers` | 99,441 | 99,441 | 0 | 5 | 14 | 9 | 0 | 0 | VERIFIED |
| `order_items` | 112,650 | 112,650 | 0 | 7 | 13 | 6 | 0 | 0 | VERIFIED |
| `payments` | 103,886 | 103,886 | 0 | 5 | 10 | 5 | 0 | 0 | VERIFIED |
| `reviews` | 99,224 | 99,224 | 0 | 7 | 16 | 9 | 145,903 | 145,903 | VERIFIED |
| `products` | 32,951 | 32,951 | 0 | 9 | 16 | 7 | 2,448 | 2,448 | VERIFIED |
| `sellers` | 3,095 | 3,095 | 0 | 4 | 9 | 5 | 0 | 0 | VERIFIED |
| `translation` | 71 | 74 | −3† | 2 | 3 | 1 | 0 | 0 | VERIFIED |
| `geolocation` | 1,000,163 | 738,332 | 261,831 | 5 | 9 | 4 | 0 | 0 | VERIFIED |
| `geography_lookup` | 1,000,163 | 19,177 | 980,986 | 5 | 13 | 8 | 0 | 332‡ | VERIFIED |

*\*Exact accounting on `orders`: `4,908` raw + `5,942` (`2,971` ineligible orders × 2 nullable SLA flags) + `2,965` (`NULL` `delivery_duration_days` for orders lacking delivery date) = `13,815`.*  
*†Added 2 manual English translations + 1 `unknown` category mapping row.*  
*‡`162` fallback zip rows + `4` geo prefixes whose only coordinates were out-of-Brazil = `166` rows × 2 (`median_lat`, `median_lng`) = `332` NULL cells.*

---

## F. Processed Dataset Inventory

All 10 files live in `data/processed/staging/` (exact sizes & SHA-256 in `docs/PROCESSED_DATA_MANIFEST.csv`):
`orders_clean.csv` (`99,441×27`), `customers_clean.csv` (`99,441×14`), `order_items_clean.csv` (`112,650×13`), `payments_clean.csv` (`103,886×10`), `reviews_clean.csv` (`99,224×16`), `products_clean.csv` (`32,951×16`), `sellers_clean.csv` (`3,095×9`), `category_translation_clean.csv` (`74×3`), `geolocation_clean.csv` (`738,332×9`), and `geography_lookup.csv` (`19,177×13`).

---

## G. Financial Reconciliation (Exact `Decimal` / Integer Centavos)

| Metric | Raw Source (BRL) | Processed Staging (BRL) | Phase 2 Benchmark (BRL) | Diff (Centavos) |
|---|---:|---:|---:|---:|
| All-Orders Merchandise (`price`) | R$13,591,643.70 | R$13,591,643.70 | — | **0** |
| All-Orders Freight (`freight_value`) | R$2,251,909.54 | R$2,251,909.54 | — | **0** |
| All-Orders Payments (`payment_value`) | R$16,008,872.12 | R$16,008,872.12 | — | **0** |
| **Delivered GMV (`price`)** | **R$13,221,498.11** | **R$13,221,498.11** | **R$13,221,498.11** | **0** |
| **Delivered Freight** | **R$2,198,275.64** | **R$2,198,275.64** | **R$2,198,275.64** | **0** |
| **Delivered Gross Order Value** | **R$15,419,773.75** | **R$15,419,773.75** | **R$15,419,773.75** | **0** |
| Delivered Payments (`payment_value`) | R$15,422,461.77 | R$15,422,461.77 | — | **0** |

---

## H. Automated Testing Results

- **`scripts/validate_processed_data.py`:** **`47 / 47` checks PASSED (`0` failed)** — covering raw immutability (9/9 SHA-256), row reconciliation, PK/composite uniqueness, 5-char leading-zero zips reloaded from CSV, exact centavo financial checks, FK/orphan checks, valid unmatched orders (`775`/`1`/`768`), zero-fanout dimension joins (`112,650`/`112,650`), nullable SLA flags, date-only late count (`6,534`), and complete/YoY period flags.
- **`python -m unittest discover -s tests -v`:** **`9 / 9` tests PASSED** (unit helpers, cleaner edge cases, full integration suite).
- **Unresolved validation issues:** **None.**

---

## I. Reproducibility Results

Executed `scripts/run_preprocessing.py` **twice** back-to-back on unchanged inputs. Comparing `docs/PROCESSED_DATA_MANIFEST.csv` (all 10 file sizes, row/col counts, and SHA-256 checksums) confirmed **Run #1 and Run #2 are byte-identical**.

---

## J. Project Directory Structure

```text
CommerceIQ/
├── data/
│   ├── raw/                             # 9 untouched official CSVs (gitignored)
│   └── processed/staging/               # 10 cleaned staging CSVs (gitignored)
├── src/preprocessing/
│   ├── __init__.py
│   ├── config.py
│   ├── common.py
│   ├── cleaners.py
│   └── validators.py
├── scripts/
│   ├── verify_raw_data.py
│   ├── profile_raw_data.py
│   ├── run_preprocessing.py
│   └── validate_processed_data.py
├── tests/
│   └── test_preprocessing.py
├── notebooks/
│   └── 01_data_profiling_and_eda.ipynb
├── docs/
│   ├── CLEANING_RULES_FINAL.md
│   ├── CLEANING_RULES_PROPOSAL.md
│   ├── DATA_DICTIONARY.md
│   ├── DATA_SOURCE.md
│   ├── DATASET_MANIFEST.csv
│   ├── PROCESSED_DATA_DICTIONARY.md
│   └── PROCESSED_DATA_MANIFEST.csv
├── reports/
│   ├── phase_2/
│   ├── phase_3/
│   │   ├── DATA_QUALITY_BEFORE_AFTER.csv
│   │   ├── rejected_geolocation_coordinates.csv
│   │   ├── TRANSFORMATION_LOG.csv
│   │   └── VALIDATION_RESULTS.json
│   ├── PHASE_1_REPORT.md
│   ├── PHASE_2_REPORT.md
│   └── PHASE_3_REPORT.md
├── requirements.txt
├── .gitignore
└── README.md
```

---

## K. Files Created and Modified

Created: `requirements.txt`, `src/preprocessing/{__init__,config,common,cleaners,validators}.py`, `scripts/{run_preprocessing,validate_processed_data}.py`, `tests/test_preprocessing.py`, `docs/{CLEANING_RULES_FINAL.md,PROCESSED_DATA_DICTIONARY.md,PROCESSED_DATA_MANIFEST.csv}`, `reports/phase_3/{TRANSFORMATION_LOG.csv,DATA_QUALITY_BEFORE_AFTER.csv,VALIDATION_RESULTS.json,rejected_geolocation_coordinates.csv}`, `reports/PHASE_3_REPORT.md`, and `data/processed/staging/*.csv` (10 files, gitignored).  
Modified: `README.md` (updated Phase 3 status & reproducible pipeline command).  
Untouched: `data/raw/*`, `docs/DATASET_MANIFEST.csv`, `scripts/verify_raw_data.py`, `scripts/profile_raw_data.py`, Phase 1–2 reports.

---

## L. Recommendations for Phase 4 (Database Design & Dimensional Modelling)

1. **Multi-Fact Constellation Schema:** Create separate `fact_orders` (`order_id`), `fact_order_items` (`order_id`, `order_item_id`), `fact_payments` (`order_id`, `payment_sequential`), and `fact_reviews` (`review_id`, `order_id`) — never merge child facts into one wide table.
2. **Customer Identity & Historical Geography:** Key `dim_customers` on **`customer_unique_id`** (`96,096` rows, latest-order attributes + drift flags) while putting **`customer_id`** + **`order_zip_code_prefix`** (order-time snapshot!) on `fact_orders` so historical regional metrics stay accurate for the `250` multi-zip repeat customers.
3. **Conformed Dimensions:** `dim_geography` (`geography_lookup.csv`, `19,177` rows, PK `CHAR(5)`), `dim_products` (with English + `translation_source`), `dim_sellers`, and generated `dim_date` carrying `is_complete_month` and `is_yoy_comparable`.
4. **PostgreSQL Data Types:** `CHAR(5)` / `VARCHAR` for zip codes & hex IDs; `NUMERIC(12, 2)` for all BRL monetary columns (`price`, `freight_value`, `payment_value`); `TIMESTAMP` for lifecycle events; `BOOLEAN` (nullable for SLA flags!); `SMALLINT`/`INTEGER` for counts/scores.
5. **Constraints & Anti-Fan-Out:** Enforce PKs, FKs (`NOT NULL` except optional child references), `CHECK (price > 0)`, `CHECK (review_score BETWEEN 1 AND 5)`, and build `analytics` views that pre-aggregate child facts to `order_id` before combining.

---

## M. Final Status

**PHASE 3 COMPLETED — READY FOR PHASE 4**
