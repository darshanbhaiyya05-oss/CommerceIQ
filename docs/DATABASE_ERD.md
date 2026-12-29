# CommerceIQ — Data Warehouse Entity Relationship Diagram (Phase 4)

Multi-fact **constellation schema** inside PostgreSQL schema `dw`. Every relationship is **`1 : *`**, strictly using natural business keys.

```mermaid
erDiagram
    DIM_DATE ||--o{ FACT_ORDERS : "purchase / approved / carrier / delivered / estimated"
    DIM_DATE ||--o{ FACT_ORDER_ITEMS : "purchase_date_key"
    DIM_DATE ||--o{ FACT_PAYMENTS : "purchase_date_key"
    DIM_DATE ||--o{ FACT_REVIEWS : "purchase / creation / answer"

    DIM_ORDER_STATUS ||--o{ FACT_ORDERS : "order_status"
    DIM_ORDER_STATUS ||--o{ FACT_ORDER_ITEMS : "order_status"
    DIM_ORDER_STATUS ||--o{ FACT_PAYMENTS : "order_status"
    DIM_ORDER_STATUS ||--o{ FACT_REVIEWS : "order_status"

    DIM_GEOGRAPHY ||--o{ DIM_CUSTOMERS : "latest_zip_code_prefix"
    DIM_GEOGRAPHY ||--o{ DIM_SELLERS : "seller_zip_code_prefix"
    DIM_GEOGRAPHY ||--o{ FACT_ORDERS : "order_zip_code_prefix"
    DIM_GEOGRAPHY ||--o{ FACT_ORDER_ITEMS : "order_zip_code_prefix"
    DIM_GEOGRAPHY ||--o{ FACT_PAYMENTS : "order_zip_code_prefix"
    DIM_GEOGRAPHY ||--o{ FACT_REVIEWS : "order_zip_code_prefix"

    DIM_CUSTOMERS ||--o{ FACT_ORDERS : "customer_unique_id"
    DIM_CUSTOMERS ||--o{ FACT_ORDER_ITEMS : "customer_unique_id"
    DIM_CUSTOMERS ||--o{ FACT_PAYMENTS : "customer_unique_id"
    DIM_CUSTOMERS ||--o{ FACT_REVIEWS : "customer_unique_id"

    DIM_PRODUCTS ||--o{ FACT_ORDER_ITEMS : "product_id"
    DIM_SELLERS ||--o{ FACT_ORDER_ITEMS : "seller_id"

    FACT_ORDERS ||--o{ FACT_ORDER_ITEMS : "order_id (0..N)"
    FACT_ORDERS ||--o{ FACT_PAYMENTS : "order_id (0..N)"
    FACT_ORDERS ||--o{ FACT_REVIEWS : "order_id (0..N)"

    DIM_DATE {
        date date_key PK
        smallint year_num
        smallint quarter_num
        char year_quarter
        smallint month_num
        char year_month
        boolean is_weekend
        boolean is_complete_reporting_month
        boolean is_yoy_comparable_month
    }

    DIM_ORDER_STATUS {
        varchar order_status PK
        varchar status_group
        boolean is_delivered
        boolean is_canceled
        boolean is_unavailable
        boolean is_gmv_eligible
    }

    DIM_GEOGRAPHY {
        varchar zip_code_prefix PK
        varchar representative_city
        char representative_state
        varchar macro_region
        double median_lat
        double median_lng
        boolean has_geo_conflict
        boolean has_coordinates
        varchar source_status
    }

    DIM_CUSTOMERS {
        varchar customer_unique_id PK
        date first_purchase_date_key FK
        date latest_purchase_date_key FK
        varchar latest_zip_code_prefix FK
        varchar latest_city
        char latest_state
        varchar latest_macro_region
        integer total_orders_all
        boolean has_multiple_zips
    }

    DIM_PRODUCTS {
        varchar product_id PK
        varchar product_category_name
        varchar category_english
        varchar translation_source
        numeric product_weight_g
        boolean is_invalid_weight
        boolean has_missing_dimension
    }

    DIM_SELLERS {
        varchar seller_id PK
        varchar seller_zip_code_prefix FK
        varchar seller_city
        char seller_state
        varchar seller_macro_region
        boolean has_geo_lookup_match
    }

    FACT_ORDERS {
        varchar order_id PK
        varchar customer_id UK
        varchar customer_unique_id FK
        varchar order_status FK
        varchar order_zip_code_prefix FK
        varchar order_city
        char order_state
        date purchase_date_key FK
        date delivered_date_key FK
        numeric delivery_duration_days
        boolean is_eligible_for_delivery_kpi
        boolean is_late_delivery
        boolean has_chronological_anomaly
    }

    FACT_ORDER_ITEMS {
        varchar order_id PK, FK
        integer order_item_id PK
        varchar product_id FK
        varchar seller_id FK
        varchar customer_unique_id FK
        varchar order_status FK
        varchar order_zip_code_prefix FK
        date purchase_date_key FK
        timestamp shipping_limit_date
        numeric price
        numeric freight_value
        boolean is_shipping_limit_outlier
    }

    FACT_PAYMENTS {
        varchar order_id PK, FK
        integer payment_sequential PK
        varchar customer_unique_id FK
        varchar order_status FK
        varchar order_zip_code_prefix FK
        date purchase_date_key FK
        varchar payment_type
        smallint payment_installments
        numeric payment_value
        boolean is_split_payment_order
    }

    FACT_REVIEWS {
        varchar review_id PK
        varchar order_id PK, FK
        varchar customer_unique_id FK
        varchar order_status FK
        varchar order_zip_code_prefix FK
        date purchase_date_key FK
        date review_creation_date_key FK
        date review_answer_date_key FK
        smallint review_score
        boolean is_shared_review_id
        boolean is_multi_review_order
        boolean is_created_before_delivery
    }
```

> **Note:** In Power BI, import only the **`dim_*` → `fact_*`** relationships (do not activate `fact_orders → fact_*` links directly to prevent ambiguous filter paths and accidental cross-grain aggregations).
