# CommerceIQ — Data Limitations, Assumptions & Governance Rules

Transparent documentation of every dataset constraint, analytical assumption, and out-of-scope metric.

---

## 1. Dataset & Scope Limitations
- **No Profitability, Cost, or Marketing Data:** The Olist dataset contains no COGS, seller commission fees, carrier shipping costs, refunds/chargebacks, CAC, ad spend, website traffic, sessions, or cart-abandonment events. Accordingly, **net profit, gross margin, ROI/ROAS, CAC, and website conversion rate are strictly excluded**.
- **Recorded Payments ≠ Net Cash Settlement:** `SUM(payment_value)` (`R$15,422,461.77` delivered; `R$16,008,872.12` all statuses) reflects recorded checkout transactions, not net settled bank receipts after cancellations, refunds, or fees.
- **No Human-Readable Product Names:** Products are identified solely by anonymized `product_id` hashes and translated category names (`category_english`). `610` products have missing raw categories (mapped explicitly to `Unknown`); `2` Portuguese categories (`pc_gamer`, `portateis_cozinha_e_preparadores_de_alimentos`) were manually translated (`translation_source = 'manual'`).
- **Portuguese Free-Text Reviews Excluded:** Comment titles/messages remain in `staging.reviews` only (excluded from `dw.fact_reviews` and Power BI). Text NLP / sentiment modeling is outside core scope.
- **Anomalous Source Timestamps:**
  - `4` `shipping_limit_date` records fall in **`2020`** (all from one seller: `7a241947449cc45dbfda4f9d0798d9d0`) — stored on `dw.fact_order_items` without FK to `dw.dim_date`.
  - `1,359` orders show carrier dispatch before approval; `166` before purchase; `23` delivered before carrier dispatch; `8` delivered orders lack delivery dates (`NULL` SLA flag).
  - `8,319` delivered orders received review invitations **before** actual delivery.
- **Zero-Value & Missing Records Preserved:** `775` orders have no line items, `1` order has no payment record (kept distinct from `9` confirmed `0.00` payment rows), `768` orders have no reviews (`646` delivered unreviewed), and `2` payment rows have `0` installments.

---

## 2. Analytical Assumptions & Reporting Rules
- **Currency:** All monetary metrics remain in native **Brazilian Real (BRL)** with zero currency conversion.
- **Primary GMV Definition:** `SUM(price)` on `delivered` orders (**excl. freight** = `R$13,221,498.11`). Freight (`R$2,198,275.64`) and gross order value (`R$15,419,773.75`) are tracked separately.
- **Complete Reporting Window:** **`2017-02` to `2018-08`** (`19` months with full calendar coverage). `2016-11` has **0 orders** (flagged as missing coverage, not zero demand). MoM returns `BLANK()` on `2017-02` and incomplete boundary months; YoY compares **strictly `Feb–Aug 2017` vs. `Feb–Aug 2018`** (`7` overlapping complete months).
- **Persistent vs. Order Customer ID:** `customer_id` (`99,441`) is unique per order; **`customer_unique_id` (`96,096`)** identifies persistent shoppers for repeat-purchase, RFM, and cohort analytics.
- **Historical vs. Latest Geography:** Regional/state analytics use **order-time customer location (`DimOrderGeo[order_state]`)**, never `DimCustomer[latest_state]` or conflicting zip-code prefixes (`8` multi-state CEPs exist). Seller geography (`DimSeller[seller_state]`) is kept strictly separate.
- **Fixed Historical Snapshot (`2018-10-18`):** Recency, RFM-inspired segments, and cohort retention are evaluated relative to `2018-10-18` (day after max purchase timestamp `2018-10-17 17:30:18`), **never** today's date. Ordinary date slicers do not dynamically recalculate RFM segments.
- **No Confirmed Churn or True Future CLV:** Because the window is left- and right-censored (`2016-09`–`2018-10`), inactive buyers are **never** labeled "confirmed churned", and observed spend is **never** labeled "predictive CLV".
- **Same-Day Repeat Caveat:** `29.55%` (`922 / 3,120`) of delivered repeat transitions occur on the same calendar day (`786` customers bought only on one day). Report both order-ID (`3.00%`) and distinct-day (`2.16%`) definitions.
- **Calendar-Date SLA Rule:** `order_estimated_delivery_date` is recorded at `00:00:00` midnight. Primary SLA checks `delivered_date > estimated_date` (`6,534` late / `6.77%`). Exact-timestamp comparison misclassifies `1,291` review rows (`1,280` orders, mean score `4.0333`) arriving *on the promised calendar day* as late — explaining Phase 2's preliminary `2.566` vs. Phase 7's governed `2.2718` late mean.
- **Association ≠ Causation:** Delivery delay vs. lower review score (`4.2906` on-time vs. `2.2718` late; Spearman `ρ = −0.1762`; rank-biserial `r = 0.638`; bootstrap 95% CI `[1.9787, 2.0554]`; `p < 0.001`) is **observational association**. Confounders (damaged/wrong items, `646` unreviewed delivered orders, minor repeat-buyer dependence) remain. Report `p < 0.001`, never literal `p = 0.0` float64 underflow.
- **Single-Seller Operational Attribution:** Multi-seller orders cannot fairly assign an order-level delay or review to one seller; `analytics.v_seller_scorecard` restricts SLA & review metrics strictly to **single-seller delivered orders (`n >= 30` flag)**.
- **No Market Penetration / Population Claims:** Without external IBGE population data, regional volume reflects absolute marketplace orders, not per-capita adoption.
- **No Market Basket Engine:** Only `0.80%` of orders span `>= 2` distinct categories — Apriori association rules are intentionally omitted.

---

## 3. Licensing & Redistribution (`CC BY-NC-SA 4.0`)
The Olist dataset requires attribution to **Olist** and non-commercial share-alike terms (<https://creativecommons.org/licenses/by-nc-sa/4.0/>). Raw and processed CSVs are excluded from Git. Review licensing before publishing `powerbi/CommerceIQ.pbix` (which embeds a `33.14 MB` compressed VertiPaq snapshot of the imported tables) on public channels.
