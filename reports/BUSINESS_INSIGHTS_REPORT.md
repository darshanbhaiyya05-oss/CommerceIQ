# CommerceIQ — Business Insights & Recommendations Report

> **Evidence Standard:** Every metric below comes strictly from **verified live Phase 6 & Phase 7 PostgreSQL outputs** (`reports/phase_6/KPI_RESULTS.csv`, `reports/phase_7/*.csv`, `reports/phase_7/STATISTICAL_RESULTS.json`) and Phase 2/5 source profiling. No future revenue lifts, cost savings, profitability claims, or causal effects are fabricated.

---

## 1. Customer Behaviour & Spend Concentration
- **Business Question:** Who buys on Olist, and how concentrated is observed spend?
- **Verified Finding:** Across `99,441` total orders, **`96,096`** distinct persistent shoppers (`93,358` with delivered orders) generated **`R$13,221,498.11`** in delivered GMV (`R$137.04` AOV, excl. freight). Under the fixed **`2018-10-18`** RFM-inspired snapshot, high-spend buyers (`>= R$250`, `10,984` customers = **`11.77%`** of delivered buyers) generate **`R$5,871,899.28` (`44.41%`)** of delivered GMV (`Repeat High-Spend` `1.02%` = `3.60%` GMV; `Recent High-Spend One-Time` `3.06%` = `12.06%` GMV; `Older High-Spend One-Time` `7.69%` = `28.75%` GMV).
- **Recommended Action (Evidence: High | Investigation: Medium):** Prioritize checkout reliability and delivery predictability for high-ticket orders (`>= R$250`), while avoiding unsupported "churn" outreach on older single-order buyers without email/intent data. *Limitation: no CAC, margin, or true future CLV data.*

## 2. Customer Retention Reality
- **Business Question:** Does Olist operate as a habitual repeat-purchase marketplace?
- **Verified Finding:** **`90,557` (`97.000%`)** of delivered shoppers placed only one order. Only **`2,801` (`3.000%`)** placed `>= 2` delivered `order_id`s (avg spend `R$260.05` vs. `R$137.96` one-time). Under the stricter **distinct-calendar-day** definition, repeat rate drops to **`2.158%` (`2,015` buyers)** because **`786`** repeat buyers placed orders only on the same day (`922 / 3,120` transitions = **`29.55%`** same-day). Across `19` complete cohorts (`2017-02`–`2018-08`), average **M+1 retention is `0.487%`** (`M+3`: `0.257%`, `M+6`: `0.249%`, `M+12`: `0.146%`).
- **Recommended Action (Evidence: High | Investigation: High):** Frame Olist historically as an **acquisition-driven marketplace aggregator**. Audit whether same-day repeat orders are split multi-seller checkouts before designing retention incentives. *Limitation: left- and right-censored 2016–2018 observation window.*

## 3. Product Performance & Concentration
- **Business Question:** How concentrated is merchandise GMV across the catalog?
- **Verified Finding:** **`18` of `74` categories (`24.32%`)** drive **`80%`** of delivered GMV (`26` reach `90%`). At product level, **`8,352` of `32,216` sold products (`25.93%`)** drive `80%` (`14,239` reach `90%`). Only **`0.80%`** of orders span `>= 2` distinct categories (Phase 2).
- **Recommended Action (Evidence: High | Investigation: Medium):** Concentrate catalog QA, photo standards, and fulfillment SLA monitoring on the top-18 Pareto categories. Do **not** build Apriori cross-sell engines for this basket structure. *Limitation: no SKU names, COGS, or stockout data.*

## 4. Category Growth (`Feb–Aug 2017` vs. `Feb–Aug 2018`)
- **Business Question:** Which established categories drove real marketplace expansion?
- **Verified Finding:** Total delivered GMV in the comparable 7-month window grew from **`R$2,881,657.77`** to **`R$6,293,480.12`** (**`+R$3,411,822.35`**). Two categories alone contributed **`25.63%`** of incremental growth: **`health_beauty`** (`+R$453,163.64`, `+196.04%`, `14.69%` freight burden) and **`watches_gifts`** (`+R$421,282.62`, `+218.22%`, `9.15%` freight burden), followed by `housewares` (`+R$229,669.76`, `23.18%` freight), `sports_leisure` (`+R$223,481.24`), and `bed_bath_table` (`+R$206,310.26`). Categories with `< R$1,000` 2017 baselines have `%` growth suppressed to prevent distortion.
- **Recommended Action (Evidence: Medium–High | Investigation: Medium):** Prioritize seller recruitment in low-freight, high-growth categories (`health_beauty`, `watches_gifts`, `auto`), while monitoring shipping-cost sensitivity in heavy/bulky categories (`furniture_decor` `23.36%`, `electronics` `29.99%` freight).

## 5. Regional Performance & Freight Burden
- **Business Question:** How do demand, delivery speed, freight, and seller supply vary across Brazil?
- **Verified Finding:** **Southeast** generates **`65.41%`** of delivered GMV (`R$8,648,409.57`, `15.18%` freight, `6.12%` late, `10.75` avg days, `2,287` sellers, `+127.83%` YoY). **Northeast** suffers the **highest late rate (`12.72%`, `20.01` avg days, `21.74%` freight)** with only **`56` local sellers** (`161.5` delivered orders/seller). **North** faces the longest transit (**`22.59` avg days**, `22.71%` freight, `8.57%` late, only **`5` local sellers** — `359.2` orders/seller) and slowest YoY growth (`+52.67%`). Four states (`AL`, `AP`, `RR`, `TO`) have **`0` local sellers**.
- **Recommended Action (Evidence: High | Investigation: High):** Evaluate targeted seller onboarding or regional fulfillment hubs in Northeast/North *after* obtaining external logistics cost and population data. *Limitation: no population data (cannot claim market penetration).*

## 6. Seller Concentration & Operational Accountability
- **Business Question:** How concentrated is seller GMV, and how should seller SLAs be evaluated fairly?
- **Verified Finding:** The **Top 50 sellers** generate **`R$4,390,056.74` (`33.20%`)** of delivered GMV (Phase 2: top `5%` = `52.94%`). Even among the top 25 sellers, single-seller late rates vary sharply (e.g., `#2` `53243585...` BA: `3.45%` late, `4.194` review vs. `#22` `f7ba60f8...` SP: `14.08%` late, `4.258` review; `#5` `7c67e144...` SP: `22.47` avg days, `3.508` review). Four anomalous `2020` `shipping_limit_date` rows originate from one seller (`7a241947449cc45dbfda4f9d0798d9d0`).
- **Recommended Action (Evidence: High | Investigation: Medium):** Govern seller SLAs strictly on **single-seller orders (`n >= 30`)** to avoid misattributing multi-seller delays, and enforce shipping-limit validation at seller onboarding.

## 7. Delivery Efficiency & Status Integrity
- **Business Question:** How reliable is marketplace fulfillment against promised calendar dates?
- **Verified Finding:** Live Phase 6 KPIs confirm **`96,478` delivered (`97.02%`)**, **`625` canceled (`0.63%`)**, **`609` unavailable (`0.61%`)**, **`96,470` SLA-eligible**, **`89,936` on-time (`93.23%`)**, **`6,534` late (`6.77%`, calendar-date SLA)**, and mean duration **`12.56` days** (median `10.22` days). Notice `SP` (`4.49%` late) outperforms the Northeast (`12.72%`) by nearly `3×`.
- **Recommended Action (Evidence: High | Investigation: High):** Track `canceled` and `unavailable` separately in operational dashboards, and audit upstream timestamp logging (`1,359` carrier-before-approval anomalies).

## 8. Customer Satisfaction vs. Delivery Timeliness
- **Business Question:** How is delivery timeliness associated with customer review scores?
- **Verified Finding (Primary Order-Weighted, Calendar-Date SLA, `n = 95,824` eligible reviewed delivered orders):**
  - **On-Time / Early (`89,443` orders):** mean **`4.2906`**, median `5.0`, pure 1-star **`6.58%`**, pure 5-star **`62.21%`**.
  - **Late Delivery (`6,381` orders):** mean **`2.2718`**, median `1.0`, pure 1-star **`53.69%`**, pure 5-star **`16.53%`**.
  - **Difference:** **`2.0188` score points** (1,000-resample bootstrap 95% CI: **`[1.9787, 2.0554]`**).
  - **Non-Parametric Association:** Spearman **`ρ = -0.1762`**, rank-biserial effect size **`r = 0.6380`** (large), **`p < 0.001`** *(reported below float64 underflow, never as literal `p = 0`)*. Virtually identical across both sensitivity checks (`94,430` non-shared/non-multi orders: diff `2.0223`, `r = 0.6390`; `92,747` one-order-per-customer: diff `2.0198`, `r = 0.6382`).
- **Resolution of Phase 2 (`2.566`) vs. Phase 7 (`2.2718`):** **100% explained by SLA boundary definition**, *not* duplicate reviews or status filtering. Both phases span the exact same **`96,353` review rows** (`95,824` orders). Phase 2 used exact timestamps (`delivered_ts > estimated_ts`, flagging `7,700` review rows) against midnight `00:00:00` estimates, misclassifying **`1,291` review rows (`1,280` orders)** that arrived **on the promised calendar day** (`mean = 4.0333`, `50.43%` 5-star) as late. Under the approved **calendar-date SLA**, those orders count as On-Time, leaving `6,409` genuinely late review rows (`mean = 2.2710` record-grain / `2.2718` order-weighted).
- **Recommended Action (Evidence: High for association | Causation: Not proven):** **Delivery delays are associated with lower customer satisfaction.** Improve promise-date calibration and proactive delay notifications, and stop sending review surveys before confirmed delivery (`8,319` premature surveys observed). *Limitation: observational association only; product defects, wrong items, and `646` unreviewed delivered orders can confound.*
