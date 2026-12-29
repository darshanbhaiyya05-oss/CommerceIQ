"""Set-based PostgreSQL loader for the 6 conformed dimension tables in schema `dw`."""

from __future__ import annotations

import psycopg

from .config import COMPLETE_MONTH_END, COMPLETE_MONTH_START, DIM_DATE_END, DIM_DATE_START, DW_EXPECTED_COUNTS
from .logger import ETLLogger, utcnow

DIMENSION_SQL_STEPS: list[tuple[str, str, str, str]] = [
    (
        "dw.dim_date",
        f"generate_series({DIM_DATE_START}..{DIM_DATE_END})",
        """
        INSERT INTO dw.dim_date (
            date_key, year_num, quarter_num, year_quarter, month_num, month_name,
            month_short, year_month, week_of_year, day_of_month, day_of_week_iso,
            day_name, is_weekend, is_complete_reporting_month, is_yoy_comparable_month
        )
        SELECT
            d::date AS date_key,
            EXTRACT(YEAR FROM d)::smallint AS year_num,
            EXTRACT(QUARTER FROM d)::smallint AS quarter_num,
            TO_CHAR(d, 'YYYY') || '-Q' || EXTRACT(QUARTER FROM d)::text AS year_quarter,
            EXTRACT(MONTH FROM d)::smallint AS month_num,
            TO_CHAR(d, 'FMMonth') AS month_name,
            TO_CHAR(d, 'Mon') AS month_short,
            TO_CHAR(d, 'YYYY-MM') AS year_month,
            EXTRACT(WEEK FROM d)::smallint AS week_of_year,
            EXTRACT(DAY FROM d)::smallint AS day_of_month,
            EXTRACT(ISODOW FROM d)::smallint AS day_of_week_iso,
            TO_CHAR(d, 'FMDay') AS day_name,
            (EXTRACT(ISODOW FROM d) IN (6, 7)) AS is_weekend,
            (TO_CHAR(d, 'YYYY-MM') BETWEEN %s AND %s) AS is_complete_reporting_month,
            (
                TO_CHAR(d, 'YYYY-MM') BETWEEN %s AND %s
                AND EXTRACT(MONTH FROM d)::int BETWEEN 2 AND 8
            ) AS is_yoy_comparable_month
        FROM generate_series(%s::date, %s::date, INTERVAL '1 day') AS gs(d);
        """,
        "calendar_params",
    ),
    (
        "dw.dim_order_status",
        "static_governed_status_lookup",
        """
        INSERT INTO dw.dim_order_status (
            order_status, status_group, is_delivered, is_canceled,
            is_unavailable, is_gmv_eligible, status_sort_order
        ) VALUES
            ('delivered',   'Completed',   TRUE,  FALSE, FALSE, TRUE,  1),
            ('shipped',     'In-Progress', FALSE, FALSE, FALSE, FALSE, 2),
            ('processing',  'In-Progress', FALSE, FALSE, FALSE, FALSE, 3),
            ('invoiced',    'In-Progress', FALSE, FALSE, FALSE, FALSE, 4),
            ('approved',    'In-Progress', FALSE, FALSE, FALSE, FALSE, 5),
            ('created',     'In-Progress', FALSE, FALSE, FALSE, FALSE, 6),
            ('canceled',    'Failed',      FALSE, TRUE,  FALSE, FALSE, 7),
            ('unavailable', 'Failed',      FALSE, FALSE, TRUE,  FALSE, 8);
        """,
        "no_params",
    ),
    (
        "dw.dim_geography",
        "staging.geography_lookup",
        """
        INSERT INTO dw.dim_geography (
            zip_code_prefix, representative_city, representative_state, macro_region,
            median_lat, median_lng, valid_coord_count, total_obs_count,
            has_city_conflict, has_state_conflict, has_geo_conflict,
            has_coordinates, source_status
        )
        SELECT
            zip_code_prefix, representative_city, representative_state, macro_region,
            median_lat, median_lng, valid_coord_count, total_obs_count,
            has_city_conflict, has_state_conflict, has_geo_conflict,
            has_coordinates, source_status
        FROM staging.geography_lookup
        ORDER BY zip_code_prefix;
        """,
        "no_params",
    ),
    (
        "dw.dim_products",
        "staging.products",
        """
        INSERT INTO dw.dim_products (
            product_id, product_category_name_raw, product_category_name,
            category_english, translation_source, is_category_missing_raw,
            is_category_manually_mapped, product_name_length, product_description_length,
            product_photos_qty, product_weight_g, product_length_cm,
            product_height_cm, product_width_cm, is_invalid_weight, has_missing_dimension
        )
        SELECT
            product_id, product_category_name_raw, product_category_name,
            product_category_name_english, translation_source, is_category_missing_raw,
            is_category_manually_mapped, product_name_length, product_description_length,
            product_photos_qty, product_weight_g, product_length_cm,
            product_height_cm, product_width_cm, is_invalid_weight, has_missing_dimension
        FROM staging.products
        ORDER BY product_id;
        """,
        "no_params",
    ),
    (
        "dw.dim_sellers",
        "staging.sellers",
        """
        INSERT INTO dw.dim_sellers (
            seller_id, seller_zip_code_prefix, seller_city,
            seller_state, seller_macro_region, has_geo_lookup_match
        )
        SELECT
            seller_id, seller_zip_code_prefix, seller_city,
            seller_state, seller_macro_region, has_geo_lookup_match
        FROM staging.sellers
        ORDER BY seller_id;
        """,
        "no_params",
    ),
    (
        "dw.dim_customers",
        "staging.customers + staging.orders",
        """
        WITH cust_orders AS (
            SELECT
                c.customer_unique_id,
                o.order_id,
                o.order_purchase_timestamp,
                c.customer_zip_code_prefix,
                c.customer_city,
                c.customer_state,
                c.customer_macro_region,
                c.customer_has_multiple_zips,
                c.customer_has_multiple_cities,
                c.customer_has_multiple_states,
                ROW_NUMBER() OVER (
                    PARTITION BY c.customer_unique_id
                    ORDER BY o.order_purchase_timestamp DESC, o.order_id DESC
                ) AS rn_latest
            FROM staging.customers c
            JOIN staging.orders o ON o.customer_id = c.customer_id
        ),
        cust_agg AS (
            SELECT
                customer_unique_id,
                MIN(order_purchase_timestamp)::date AS first_purchase_date_key,
                MAX(order_purchase_timestamp)::date AS latest_purchase_date_key,
                COUNT(DISTINCT order_id)::integer   AS total_orders_all,
                BOOL_OR(customer_has_multiple_zips)   AS has_multiple_zips,
                BOOL_OR(customer_has_multiple_cities) AS has_multiple_cities,
                BOOL_OR(customer_has_multiple_states) AS has_multiple_states
            FROM cust_orders
            GROUP BY customer_unique_id
        )
        INSERT INTO dw.dim_customers (
            customer_unique_id, first_purchase_date_key, latest_purchase_date_key,
            latest_zip_code_prefix, latest_city, latest_state, latest_macro_region,
            total_orders_all, has_multiple_zips, has_multiple_cities, has_multiple_states
        )
        SELECT
            a.customer_unique_id,
            a.first_purchase_date_key,
            a.latest_purchase_date_key,
            l.customer_zip_code_prefix,
            l.customer_city,
            l.customer_state,
            l.customer_macro_region,
            a.total_orders_all,
            a.has_multiple_zips,
            a.has_multiple_cities,
            a.has_multiple_states
        FROM cust_agg a
        JOIN cust_orders l
          ON l.customer_unique_id = a.customer_unique_id
         AND l.rn_latest = 1
        ORDER BY a.customer_unique_id;
        """,
        "no_params",
    ),
]


def load_all_dimensions(conn: psycopg.Connection, logger: ETLLogger) -> dict[str, int]:
    """Populate all 6 dimension tables in strict FK dependency order inside caller's transaction."""
    counts: dict[str, int] = {}
    with conn.cursor() as cur:
        for target, source, query, param_kind in DIMENSION_SQL_STEPS:
            t_start = utcnow()
            try:
                if param_kind == "calendar_params":
                    params = (
                        COMPLETE_MONTH_START,
                        COMPLETE_MONTH_END,
                        COMPLETE_MONTH_START,
                        COMPLETE_MONTH_END,
                        DIM_DATE_START,
                        DIM_DATE_END,
                    )
                    cur.execute(query, params)
                else:
                    cur.execute(query)

                row_count = int(cur.rowcount)
                expected = DW_EXPECTED_COUNTS[target]
                if row_count != expected:
                    raise RuntimeError(
                        f"Dimension load count mismatch for {target}: expected={expected}, actual={row_count}"
                    )
                counts[target] = row_count
                logger.record(
                    stage="dimension_load",
                    task_name=f"load_{target.split('.')[1]}",
                    source=source,
                    target=target,
                    start_time=t_start,
                    end_time=utcnow(),
                    extracted_rows=row_count,
                    loaded_rows=row_count,
                    rejected_rows=0,
                    status="SUCCESS",
                )
            except Exception as exc:
                logger.record(
                    stage="dimension_load",
                    task_name=f"load_{target.split('.')[1]}",
                    source=source,
                    target=target,
                    start_time=t_start,
                    end_time=utcnow(),
                    extracted_rows=0,
                    loaded_rows=0,
                    rejected_rows=0,
                    status="FAILED",
                    error_details=f"{type(exc).__name__}: {exc}",
                )
                raise
    return counts
