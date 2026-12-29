# CommerceIQ — Power Query (M) Data Connections

> **Security Rule:** Zero passwords, usernames, or connection tokens are stored in Power Query M code. Power BI prompts securely for your PostgreSQL credentials locally via Windows/Database authentication (recommended: approved read-only role `commerceiq_bi_ro` created via [`database/powerbi/01_create_readonly_role.sql`](../database/powerbi/01_create_readonly_role.sql)).

---

## 1. Parameters *(Create first via Home → Transform Data → Manage Parameters)*

| Parameter Name | Type | Required | Current Value |
|---|---|---|---|
| `pServer` | Text | Yes | `127.0.0.1:5432` |
| `pDatabase` | Text | Yes | `commerceiq` |

*(Both parameters use Import mode. Change them in one place to point at a staging or cloud PostgreSQL host later.)*

---

## 2. Shared Base Connection Query (`fnCommerceIQSource`)

Create a Blank Query named `CommerceIQ_DB` (disable **Enable Load** so it doesn't appear in the model):

```powerquery
let
    Source = PostgreSQL.Database(pServer, pDatabase)
in
    Source
```

---

## 3. Dimension Queries *(Import Mode)*

### `DimDate` (`dw.dim_date` — 852 rows)
```powerquery
let
    Source = CommerceIQ_DB{[Schema="dw", Item="dim_date"]}[Data],
    Typed  = Table.TransformColumnTypes(Source, {
        {"date_key", type date},
        {"year_num", Int64.Type},
        {"quarter_num", Int64.Type},
        {"year_quarter", type text},
        {"month_num", Int64.Type},
        {"month_name", type text},
        {"month_short", type text},
        {"year_month", type text},
        {"week_of_year", Int64.Type},
        {"day_of_month", Int64.Type},
        {"day_of_week_iso", Int64.Type},
        {"day_name", type text},
        {"is_weekend", type logical},
        {"is_complete_reporting_month", type logical},
        {"is_yoy_comparable_month", type logical}
    })
in
    Typed
```
*Post-load:* Right-click `DimDate` → **Mark as date table** → `date_key`. Set **Sort by Column**: `month_name` by `month_num`, `month_short` by `month_num`, `day_name` by `day_of_week_iso`.

### `DimOrderStatus` (`dw.dim_order_status` — 8 rows)
```powerquery
let
    Source = CommerceIQ_DB{[Schema="dw", Item="dim_order_status"]}[Data]
in
    Source
```
*Post-load:* Sort `order_status` by `status_sort_order`.

### `DimOrderGeo` (`analytics.v_bi_dim_order_geo` — 27 rows)
```powerquery
let
    Source = CommerceIQ_DB{[Schema="analytics", Item="v_bi_dim_order_geo"]}[Data],
    Typed  = Table.TransformColumnTypes(Source, {
        {"order_state", type text},
        {"order_macro_region", type text},
        {"state_name", type text},
        {"country_name", type text},
        {"state_lat", type number},
        {"state_lng", type number}
    })
in
    Typed
```
*Post-load Data Categories:* `state_name` → **State or Province**, `country_name` → **Country**, `state_lat` → **Latitude**, `state_lng` → **Longitude**. Set **Don't summarize** on `state_lat` / `state_lng`.

### `DimCustomer` (`analytics.v_bi_dim_customer` — 96,096 rows)
```powerquery
let
    Source = CommerceIQ_DB{[Schema="analytics", Item="v_bi_dim_customer"]}[Data]
in
    Source
```
*Post-load:* Sort `customer_segment_snapshot` by `segment_sort_order_snapshot`. Hide `latest_*` columns or rename with `(Latest Observed)` suffix to prevent confusion with historical order-time geography.

### `DimProduct` (`dw.dim_products` — 32,951 rows)
```powerquery
let
    Source = CommerceIQ_DB{[Schema="dw", Item="dim_products"]}[Data],
    Kept   = Table.SelectColumns(Source, {
        "product_id",
        "product_category_name",
        "category_english",
        "translation_source",
        "is_category_missing_raw",
        "is_category_manually_mapped",
        "product_weight_g",
        "product_photos_qty",
        "is_invalid_weight"
    })
in
    Kept
```

### `DimSeller` (`dw.dim_sellers` — 3,095 rows)
```powerquery
let
    Source = CommerceIQ_DB{[Schema="dw", Item="dim_sellers"]}[Data]
in
    Source
```
*Post-load:* Ensure `seller_zip_code_prefix` stays **Text** (preserves leading zeros!).

---

## 4. Fact Queries *(Import Mode — Lean BI Views)*

### `FactOrders` (`analytics.v_bi_fact_orders` — 99,441 rows)
```powerquery
let
    Source = CommerceIQ_DB{[Schema="analytics", Item="v_bi_fact_orders"]}[Data],
    Typed  = Table.TransformColumnTypes(Source, {
        {"purchase_date_key", type date},
        {"delivered_date_key", type date},
        {"estimated_date_key", type date},
        {"delivery_duration_days", type number}
    })
in
    Typed
```

### `FactOrderItems` (`analytics.v_bi_fact_order_items` — 112,650 rows)
```powerquery
let
    Source = CommerceIQ_DB{[Schema="analytics", Item="v_bi_fact_order_items"]}[Data],
    Typed  = Table.TransformColumnTypes(Source, {
        {"purchase_date_key", type date},
        {"price", Currency.Type},
        {"freight_value", Currency.Type},
        {"gross_item_value", Currency.Type}
    })
in
    Typed
```

### `FactPayments` (`analytics.v_bi_fact_payments` — 103,886 rows)
```powerquery
let
    Source = CommerceIQ_DB{[Schema="analytics", Item="v_bi_fact_payments"]}[Data],
    Typed  = Table.TransformColumnTypes(Source, {
        {"purchase_date_key", type date},
        {"payment_installments", Int64.Type},
        {"payment_value", Currency.Type}
    })
in
    Typed
```

### `FactReviews` (`analytics.v_bi_fact_reviews` — 99,224 rows)
```powerquery
let
    Source = CommerceIQ_DB{[Schema="analytics", Item="v_bi_fact_reviews"]}[Data],
    Typed  = Table.TransformColumnTypes(Source, {
        {"purchase_date_key", type date},
        {"review_creation_date_key", type date},
        {"review_score", Int64.Type},
        {"review_response_hours", type number}
    })
in
    Typed
```

---

## 5. Disconnected Snapshot Queries *(No Relationships!)*

### `CohortRetentionSnapshot` (`analytics.v_customer_cohort_retention` — 190 rows)
```powerquery
let
    Source = CommerceIQ_DB{[Schema="analytics", Item="v_customer_cohort_retention"]}[Data]
in
    Source
```
*Post-load:* Sort `cohort_year_month` by `cohort_month`. Set `retention_pct` format to `0.00"%"` (or divide by 100 as custom column for `%` formatting).

### `CategoryGrowthSnapshot` (`analytics.v_category_growth` — 73 rows)
```powerquery
let
    Source = CommerceIQ_DB{[Schema="analytics", Item="v_category_growth"]}[Data]
in
    Source
```

### `SellerScorecardSnapshot` (`analytics.v_seller_scorecard` — 2,970 rows)
```powerquery
let
    Source = CommerceIQ_DB{[Schema="analytics", Item="v_seller_scorecard"]}[Data]
in
    Source
```

---

## 6. Verification Step in Power Query Editor
Before clicking **Close & Apply**:
1. Run `database/powerbi/02_create_bi_views.sql` locally against `commerceiq`.
2. Confirm **0 errors** in every query's column profiling bar.
3. Verify exact row counts (`DimDate` 852, `DimOrderStatus` 8, `DimOrderGeo` 27, `DimCustomer` 96,096, `DimProduct` 32,951, `DimSeller` 3,095, `FactOrders` 99,441, `FactOrderItems` 112,650, `FactPayments` 103,886, `FactReviews` 99,224).
4. Disable **Auto Date/Time** in **File → Options → Current File → Data Load** (saves significant RAM!).
