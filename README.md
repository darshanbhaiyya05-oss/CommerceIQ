# CommerceIQ — E-Commerce Business & Customer Growth Intelligence Platform

An end-to-end, reproducible analytics engineering and business intelligence platform built on **~100,000 real Brazilian e-commerce orders (Olist, 2016–2018)** — spanning immutable raw data verification, Python data cleaning, PostgreSQL dimensional warehousing, idempotent bulk ETL, advanced SQL & statistical analysis, and an interactive **6-page Power BI executive dashboard**.

> **Analytical Integrity Standard:** All monetary values are reported in native **BRL (Brazilian Real)**. Unsupported metrics — net profit, gross margin, COGS, CAC, marketing ROI/ROAS, website conversion, confirmed churn, and predictive future CLV — are **explicitly excluded**. Statistical findings are reported strictly as **associations, not proven causation**.

---

## Business Problem

E-commerce operations generate fragmented records across orders, items, payments, reviews, products, sellers, and geolocation. Joining raw tables directly causes severe fan-out duplication (**`+28.55%` inflated payment value**, **`+5.02%` inflated merchandise GMV**). **CommerceIQ** transforms those raw files into a governed analytical warehouse and interactive BI layer answering:

- How is marketplace GMV performing across complete and year-over-year comparable periods?
- Which categories and products drive concentration and real incremental growth?
- How often do customers actually repurchase, and how does retention behave over time?
- Where do freight burden, seller density, and delivery delays create regional risk?
- How strongly are delivery delays **associated** with lower customer satisfaction?

---

## Project Objectives

1. Preserve immutable raw source data with cryptographic SHA-256 verification.
2. Build a deterministic, testable Python cleaning and preprocessing pipeline.
3. Architect a **multi-fact constellation star schema** in PostgreSQL preventing fan-out duplication.
4. Implement an atomic, idempotent bulk `COPY` ETL pipeline with full financial reconciliation.
5. Publish governed SQL KPI views, modified RFM segmentation, cohort diagnostics, and non-parametric statistical tests.
6. Deliver a reconciled, executive-ready Power BI semantic model (`51` DAX measures) and 6-page interactive report.

---

## Technology Stack

| Layer | Technologies |
|---|---|
| **Data Processing & QA** | Python `3.13.7`, Pandas `3.0.3`, NumPy `2.4.4`, `unittest` |
| **EDA & Statistics** | Jupyter Notebook, Matplotlib `3.11.1`, Seaborn `0.13.2`, SciPy `1.18.0` |
| **Data Warehouse & SQL** | PostgreSQL `18.6`, CTEs, Window Functions, Analytical Views |
| **ETL Pipeline** | Psycopg 3 (`3.3.11`) `COPY FROM STDIN`, Atomic Transactions, `getpass` Auth |
| **Business Intelligence** | Power BI Desktop, Power Query (M), TMDL, DAX (`51` Measures) |
| **Version Control** | Git & GitHub *(raw/processed CSVs excluded via `.gitignore`)* |

---

## End-to-End Architecture

```mermaid
flowchart LR
    A["Raw Olist CSVs (9 files)\n120.34 MiB | SHA-256 Verified"] --> B["Python Preprocessing\n10 Clean Staging CSVs\n47/47 Checks"]
    B --> C["Psycopg 3 Bulk COPY ETL\nAtomic & Idempotent\n38/38 Checks"]
    C --> D["PostgreSQL 18.6 Warehouse\nstaging | dw (6 dims, 4 facts)\nanalytics (33 views)"]
    D --> E["Advanced Python Stats\nSpearman, Mann-Whitney U,\nBootstrap 95% CI (16/16 Checks)"]
    D --> F["Power BI Semantic Model\nImport Mode | 20 Relationships\n51 Audited DAX Measures"]
    F --> G["6-Page Interactive Dashboard\nExecutive · Sales · Customers\nProducts · Regions · Sellers"]
```

---

## Dataset Description & Attribution

- **Dataset:** [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) (Kaggle ID `55151`, Version `2`)
- **Publisher / Creator:** Olist (`olistbr`) / Francisco Magioli
- **Coverage:** `99,441` orders (`2016-09-04` to `2018-10-17`); **complete reporting window:** `2017-02` to `2018-08` (`19` months)
- **License:** **CC BY-NC-SA 4.0** (Attribution–NonCommercial–ShareAlike 4.0 International)
- **Redistribution Policy:** Raw (`data/raw/`) and processed (`data/processed/`) CSVs are **excluded from Git**. See [`docs/DATA_SOURCE.md`](docs/DATA_SOURCE.md) and [`docs/PROJECT_SETUP.md`](docs/PROJECT_SETUP.md) for download & checksum reproduction instructions.

---

## Data Warehouse Design (`commerceiq`)

A **multi-fact constellation star schema** separates natural data grains to prevent fan-out inflation:

- **Schemas:** `staging` (`10` tables) · `dw` (`6` dimensions + `4` facts) · `analytics` (`16` core + `11` advanced + `6` lean Power BI views)
- **Dimensions:** `dim_date` (`852` days), `dim_order_status` (`8`), `dim_geography` (`19,177` zip prefixes), `dim_customers` (`96,096` persistent `customer_unique_id`), `dim_products` (`32,951`), `dim_sellers` (`3,095`)
- **Facts:** `fact_orders` (`99,441`), `fact_order_items` (`112,650`), `fact_payments` (`103,886` — no product/seller FK), `fact_reviews` (`99,224` — composite PK `(review_id, order_id)`)
- **Integrity:** `31` foreign keys, `32` CHECK constraints, `27` analytical indexes, `8` rolled-back constraint tests passed.
- **Historical Geography:** Order-time `order_state` / `order_macro_region` propagated safely via many-to-one joins to all 4 Power BI fact views (`analytics.v_bi_dim_order_geo`, `27` states) — seller geography kept strictly separate.

See [`docs/DATABASE_ARCHITECTURE.md`](docs/DATABASE_ARCHITECTURE.md) and [`docs/DATABASE_ERD.md`](docs/DATABASE_ERD.md).

---

## ETL Pipeline & SQL Analytics

- **ETL (`src/etl/`):** Bulk `COPY FROM STDIN` in dependency order with exact `Decimal` cent-level reconciliation (`diff = R$0.00`), full rollback on failure, and idempotent no-op detection (`INITIAL_LOAD`: `119.064s`; `IDEMPOTENT_NOOP_CHECK`: `35.4728s`, `10/10` exact staging multiset equivalence).
- **SQL Analytics (`database/analytics/`):** Fan-out-free `v_order_summary` (`99,441` exact orders), `v_monthly_growth` (exact `-12m` YoY date shift, rolling 3M, cumulative GMV), `v_category_performance` (Pareto), `v_regional_diagnostics`, `v_seller_scorecard` (strictly single-seller orders for SLA/reviews, `n >= 30`), `v_customer_segments` (6 mutually exclusive modified RFM segments as of `2018-10-18`), and `v_customer_cohort_retention` (right-censored cells excluded, never `0%`).

---

## Power BI Executive Dashboard (6 Pages)

Built with a custom Dark Navy (`#0F2942`) + Teal (`#0D9488`) theme ([`powerbi/commerceiq_theme.json`](powerbi/commerceiq_theme.json)), single-direction constellation model (`15` tables in `CommerceIQ_Final.pbix` incl. `DimCategory` Page 4 slicer helper, `20` documented baseline relationships: `18` active + `2` inactive, zero bidirectional), disconnected snapshot tables, and **`51` audited DAX measures** ([`powerbi/CommerceIQ_Measures.tmdl`](powerbi/CommerceIQ_Measures.tmdl)).

### 1. Executive Overview
![Executive Overview](powerbi/screenshots/01_executive_overview.png)

### 2. Sales, Growth & Payments
![Sales, Growth & Payments](powerbi/screenshots/02_sales_growth.png)

### 3. Customer & Retention Analytics
![Customer & Retention Analytics](powerbi/screenshots/03_customer_retention.png)

### 4. Product & Category Performance
![Product & Category Performance](powerbi/screenshots/04_product_category.png)

### 5. Regional & Market Analytics
![Regional & Market Analytics](powerbi/screenshots/05_regional_market.png)

### 6. Seller & Operational Performance
![Seller & Operational Performance](powerbi/screenshots/06_seller_operations.png)

---

## Key Business Findings

| Domain | Verified Metric / Insight |
|---|---|
| **Scale & Value** | `99,441` total orders · `96,478` delivered (`97.02%`) · **`R$13,221,498.11`** GMV (excl. freight) · `R$137.04` AOV · `R$2,198,275.64` freight · `R$15,422,461.77` delivered recorded payments *(not net settled revenue)* |
| **Customer Retention** | `96,096` unique shoppers (`93,358` delivered) · **`3.00%`** repeat rate by `order_id` (`2,801` buyers) · **`2.16%`** by distinct day (`2,015`; `29.55%` transitions same-day) · avg M+1 cohort retention **`0.487%`** |
| **Catalog Concentration** | **`18` of `74` categories (`24.32%`)** drive **`~80%`** of GMV · `32,216` sold products · `0.80%` multi-category orders (no Apriori engine justified) |
| **Comparable YoY Growth (`Feb–Aug`)** | `R$2,881,657.77` (2017) → `R$6,293,480.12` (2018) (**`+R$3,411,822.35`**, **`+118.40%`**) · led by `health_beauty` (`+R$453,163.64`) and `watches_gifts` (`+R$421,282.62`) |
| **Regional Disparity** | Southeast = `65.41%` GMV (`6.12%` late, `10.75 d`, `2,287` sellers) · Northeast = `12.72%` late (`20.01 d`, `21.74%` freight, `56` sellers) · North = `22.59 d` (`5` sellers) · `4` states (`AL, AP, RR, TO`) have `0` local sellers |
| **Seller Concentration** | `2,970` delivered-active sellers · Top 50 generate **`33.20%`** of GMV (`R$4.39M`) |
| **Delivery vs. Satisfaction** | `96,470` SLA-eligible · **`93.23%`** on-time · **`6.77%`** late (`6,534`, calendar-date SLA) · **Delivery delays are associated with lower customer satisfaction:** `4.2906` on-time vs. `2.2718` late (`diff = 2.0188`, 95% CI `[1.9787, 2.0554]`, Spearman `ρ = −0.1762`, rank-biserial `r = 0.638`, `p < 0.001`) |

> **Why `2.2718` vs. preliminary `2.566`?** `order_estimated_delivery_date` is stored at `00:00:00` midnight. Exact-timestamp comparison misclassified `1,291` review rows (`1,280` orders, mean **`4.0333`**) arriving *on the promised calendar day* as late. The governed calendar-date SLA fixes this transparently.

---

## Validation & Automated Test Results

| Layer | Suite | Verified Result |
|---|---|---|
| Raw Data Integrity | `scripts/verify_raw_data.py` | **`9/9`** SHA-256 baseline matches (`exit 0`) |
| Preprocessing QA | `scripts/validate_processed_data.py` | **`47/47`** checks passed (`exit 0`) |
| Python Unit Tests | `python -m unittest discover -s tests -v` | **`37/37`** tests passed (`exit 0`) |
| PostgreSQL Constraints | `database/06_test_constraints.sql` | **`8/8`** rolled-back tests passed (`exit 0`) |
| ETL Warehouse Load | `scripts/run_etl.py` (`INITIAL_LOAD` + no-op) | **`38/38`** checks passed; `10/10` exact staging equivalence |
| Core SQL Analytics | `scripts/run_analytics.py` | **`30/30`** checks passed + `EXPLAIN ANALYZE` benchmarks |
| Advanced SQL & Stats | `scripts/run_advanced_analytics.py` | **`16/16`** checks passed + `12` charts exported |
| TMDL & DAX Library | Static DAG/schema check + user live DAX Query View | **`51/51`** TMDL valid (`0` cycles); **initial `50` measures / `10` blocks + Block 11 Top-20 Pareto `PASS` (`diff = R$0.00`)**; *74th-category check not executed under `TOPN(20)`* |
| Security & Secrets | Repo text scan (`145` files) + PBIX metadata scan | **`0`** hardcoded secrets / **`0`** risky files |

*(Note: `powerbi/*.pbix`, `data/raw/`, and `data/processed/` are excluded from this repository via `.gitignore`. All 6 screenshots, TMDL, DAX validation queries, theme, and SQL scripts are included.)*

---

## Repository Structure

```text
CommerceIQ/
├── data/                     # Immutable raw/ & generated processed/ (Git-ignored)
├── src/
│   ├── preprocessing/        # Modular cleaners, config, common helpers & validators
│   ├── database/             # Secure Psycopg 3 connection manager (getpass)
│   └── etl/                  # Bulk COPY staging, dim, fact loaders & validators
├── database/
│   ├── 00..06_*.sql          # Schema, staging, dimensions, facts, indexes & tests
│   ├── analytics/            # 16 core executive, growth, product, geo & review views
│   ├── analytics/advanced/   # 11 advanced RFM, cohort, YoY, seller & stats views
│   └── powerbi/              # Read-only role template & 6 lean BI serving views
├── scripts/                  # CLI entrypoints for verify, profile, ETL & analytics
├── notebooks/                # 01_data_profiling_and_eda & 02_advanced_business_analytics
├── powerbi/                  # Theme JSON, TMDL, DAX queries, guides & 6 screenshots (.pbix Git-ignored)
├── tests/                    # 37 automated unit & static-audit tests
├── docs/                     # Setup, limitations, interview guide, dictionaries & ERDs
├── reports/                  # Phase 1–8 reports, final report & aggregated CSV/JSON outputs
├── .env.example              # Non-sensitive config placeholders only
├── .gitignore                # Excludes datasets, secrets, caches, venv & PG dumps
└── requirements.txt          # Pinned Python 3.13 dependencies
```

---

## Local Setup & Reproduction

Follow [`docs/PROJECT_SETUP.md`](docs/PROJECT_SETUP.md) for step-by-step commands covering dataset download, Python preprocessing, PostgreSQL DDL, ETL execution, SQL analytics deployment, and Power BI refresh.

## Documentation Hub

- [`reports/FINAL_PROJECT_REPORT.md`](reports/FINAL_PROJECT_REPORT.md) — Executive project summary & GitHub readiness
- [`reports/BUSINESS_INSIGHTS_REPORT.md`](reports/BUSINESS_INSIGHTS_REPORT.md) — Business recommendations & evidence strength
- [`docs/PROJECT_SETUP.md`](docs/PROJECT_SETUP.md) — Complete local reproduction guide
- [`docs/PROJECT_LIMITATIONS.md`](docs/PROJECT_LIMITATIONS.md) — Data limits, assumptions & CC BY-NC-SA 4.0 terms
- [`docs/PROJECT_INTERVIEW_GUIDE.md`](docs/PROJECT_INTERVIEW_GUIDE.md) — Portfolio & technical interview talking points
- [`docs/KPI_DEFINITIONS.md`](docs/KPI_DEFINITIONS.md) — Authoritative SQL ↔ DAX KPI contract
