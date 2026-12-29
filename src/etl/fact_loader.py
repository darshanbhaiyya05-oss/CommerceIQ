"""Set-based PostgreSQL loader for the 4 grain-separated fact tables in schema `dw`."""

from __future__ import annotations

import psycopg

from .config import DW_EXPECTED_COUNTS
from .logger import ETLLogger, utcnow

FACT_SQL_STEPS: list[tuple[str, str, str]] = [
    (
        "dw.fact_orders",
        "staging.orders + staging.customers",
        """
        INSERT INTO dw.fact_orders (
            order_id, customer_id, customer_unique_id, order_status,
            order_zip_code_prefix, order_city, order_state, order_macro_region,
            purchase_date_key, approved_date_key, carrier_date_key,
            delivered_date_key, estimated_date_key,
            order_purchase_timestamp, order_approved_at, order_delivered_carrier_date,
            order_delivered_customer_date, order_estimated_delivery_date,
            delivery_duration_days, is_delivered_missing_date,
            is_non_delivered_with_delivery_date, has_missing_required_timestamp,
            has_carrier_before_approved, has_carrier_before_purchase,
            has_delivery_before_carrier, has_chronological_anomaly,
            is_delivery_duration_valid, is_delivery_outlier_gt_60d,
            is_eligible_for_delivery_kpi, is_late_delivery, is_late_delivery_exact_ts,
            is_complete_reporting_month, is_yoy_comparable_month
        )
        SELECT
            o.order_id,
            o.customer_id,
            c.customer_unique_id,
            o.order_status,
            c.customer_zip_code_prefix,
            c.customer_city,
            c.customer_state,
            c.customer_macro_region,
            o.order_purchase_timestamp::date,
            o.order_approved_at::date,
            o.order_delivered_carrier_date::date,
            o.order_delivered_customer_date::date,
            o.order_estimated_delivery_date::date,
            o.order_purchase_timestamp,
            o.order_approved_at,
            o.order_delivered_carrier_date,
            o.order_delivered_customer_date,
            o.order_estimated_delivery_date,
            o.delivery_duration_days,
            o.is_delivered_missing_date,
            o.is_non_delivered_with_delivery_date,
            o.has_missing_required_timestamp,
            o.has_carrier_before_approved,
            o.has_carrier_before_purchase,
            o.has_delivery_before_carrier,
            o.has_chronological_anomaly,
            o.is_delivery_duration_valid,
            o.is_delivery_outlier_gt_60d,
            o.is_eligible_for_delivery_kpi,
            o.is_late_delivery,
            o.is_late_delivery_exact_ts,
            o.is_complete_reporting_month,
            o.is_yoy_comparable_month
        FROM staging.orders o
        JOIN staging.customers c ON c.customer_id = o.customer_id
        ORDER BY o.order_id;
        """,
    ),
    (
        "dw.fact_order_items",
        "staging.order_items + dw.fact_orders",
        """
        INSERT INTO dw.fact_order_items (
            order_id, order_item_id, product_id, seller_id,
            customer_unique_id, order_status, order_zip_code_prefix, purchase_date_key,
            shipping_limit_date, price, freight_value, shipping_limit_gap_days,
            is_shipping_limit_future_outlier, is_shipping_limit_gap_gt_60d,
            is_shipping_limit_outlier
        )
        SELECT
            i.order_id,
            i.order_item_id,
            i.product_id,
            i.seller_id,
            fo.customer_unique_id,
            fo.order_status,
            fo.order_zip_code_prefix,
            fo.purchase_date_key,
            i.shipping_limit_date,
            i.price,
            i.freight_value,
            i.shipping_limit_gap_days,
            i.is_shipping_limit_future_outlier,
            i.is_shipping_limit_gap_gt_60d,
            i.is_shipping_limit_outlier
        FROM staging.order_items i
        JOIN dw.fact_orders fo ON fo.order_id = i.order_id
        ORDER BY i.order_id, i.order_item_id;
        """,
    ),
    (
        "dw.fact_payments",
        "staging.payments + dw.fact_orders",
        """
        INSERT INTO dw.fact_payments (
            order_id, payment_sequential,
            customer_unique_id, order_status, order_zip_code_prefix, purchase_date_key,
            payment_type, payment_installments, payment_value,
            is_zero_payment, is_zero_installments,
            is_undefined_payment_type, is_split_payment_order
        )
        SELECT
            p.order_id,
            p.payment_sequential,
            fo.customer_unique_id,
            fo.order_status,
            fo.order_zip_code_prefix,
            fo.purchase_date_key,
            p.payment_type,
            p.payment_installments,
            p.payment_value,
            p.is_zero_payment,
            p.is_zero_installments,
            p.is_undefined_payment_type,
            p.is_split_payment_order
        FROM staging.payments p
        JOIN dw.fact_orders fo ON fo.order_id = p.order_id
        ORDER BY p.order_id, p.payment_sequential;
        """,
    ),
    (
        "dw.fact_reviews",
        "staging.reviews + dw.fact_orders (text comments excluded from dw)",
        """
        INSERT INTO dw.fact_reviews (
            review_id, order_id,
            customer_unique_id, order_status, order_zip_code_prefix,
            purchase_date_key, review_creation_date_key, review_answer_date_key,
            review_score, review_creation_date, review_answer_timestamp,
            review_response_hours, has_comment_title, has_comment_message,
            is_shared_review_id, is_multi_review_order,
            has_answer_before_creation, is_created_before_purchase,
            is_created_before_delivery
        )
        SELECT
            r.review_id,
            r.order_id,
            fo.customer_unique_id,
            fo.order_status,
            fo.order_zip_code_prefix,
            fo.purchase_date_key,
            r.review_creation_date::date,
            r.review_answer_timestamp::date,
            r.review_score,
            r.review_creation_date,
            r.review_answer_timestamp,
            r.review_response_hours,
            r.has_comment_title,
            r.has_comment_message,
            r.is_shared_review_id,
            r.is_multi_review_order,
            r.has_answer_before_creation,
            r.is_created_before_purchase,
            r.is_created_before_delivery
        FROM staging.reviews r
        JOIN dw.fact_orders fo ON fo.order_id = r.order_id
        ORDER BY r.review_id, r.order_id;
        """,
    ),
]


def load_all_facts(conn: psycopg.Connection, logger: ETLLogger) -> dict[str, int]:
    """Populate all 4 fact tables in FK dependency order inside caller's transaction."""
    counts: dict[str, int] = {}
    with conn.cursor() as cur:
        for target, source, query in FACT_SQL_STEPS:
            t_start = utcnow()
            try:
                cur.execute(query)
                row_count = int(cur.rowcount)
                expected = DW_EXPECTED_COUNTS[target]
                if row_count != expected:
                    raise RuntimeError(
                        f"Fact load count mismatch for {target}: expected={expected}, actual={row_count}"
                    )
                counts[target] = row_count
                logger.record(
                    stage="fact_load",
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
                    stage="fact_load",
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
