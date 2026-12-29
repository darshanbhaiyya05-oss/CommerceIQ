"""Comprehensive post-load PostgreSQL validation, 3-way financial reconciliation & fan-out checks."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import pandas as pd
import psycopg
from psycopg import sql

from .config import (
    BUSINESS_BENCHMARKS,
    DW_EXPECTED_COUNTS,
    FINANCIAL_BENCHMARKS_BRL,
    REQUIRED_SCHEMAS,
    STAGING_LOAD_SPEC,
)
from .extract import compute_csv_financial_totals


def _qident(qualified_name: str) -> sql.Identifier:
    schema, table = qualified_name.split(".", 1)
    return sql.Identifier(schema, table)


def verify_schema_and_tables(conn: psycopg.Connection) -> dict[str, Any]:
    """Confirm database name is `commerceiq`, all 3 schemas exist, and all 20 tables exist."""
    with conn.cursor() as cur:
        cur.execute("SELECT current_database(), version();")
        db_name, pg_ver = cur.fetchone()
        if db_name != "commerceiq":
            raise RuntimeError(f"Connected to wrong database '{db_name}' (expected 'commerceiq').")

        cur.execute(
            "SELECT schema_name FROM information_schema.schemata WHERE schema_name = ANY(%s);",
            (list(REQUIRED_SCHEMAS),),
        )
        found_schemas = {r[0] for r in cur.fetchall()}
        missing_schemas = sorted(set(REQUIRED_SCHEMAS) - found_schemas)
        if missing_schemas:
            raise RuntimeError(f"Missing required schemas: {missing_schemas}")

        expected_tables = [s["table"] for s in STAGING_LOAD_SPEC] + list(DW_EXPECTED_COUNTS.keys())
        cur.execute(
            """
            SELECT table_schema || '.' || table_name
            FROM information_schema.tables
            WHERE table_schema IN ('staging', 'dw') AND table_type = 'BASE TABLE';
            """
        )
        found_tables = {r[0] for r in cur.fetchall()}
        missing_tables = sorted(set(expected_tables) - found_tables)
        if missing_tables:
            raise RuntimeError(f"Missing required tables: {missing_tables}")

    return {"database": db_name, "pg_version": pg_ver, "schemas_ok": True, "tables_ok": True, "table_count": len(expected_tables)}


def fetch_all_row_counts(conn: psycopg.Connection) -> dict[str, int]:
    """Query exact COUNT(*) independently for all 20 staging + dw tables."""
    all_tables = [s["table"] for s in STAGING_LOAD_SPEC] + list(DW_EXPECTED_COUNTS.keys())
    counts: dict[str, int] = {}
    with conn.cursor() as cur:
        for tbl in all_tables:
            cur.execute(sql.SQL("SELECT COUNT(*) FROM {};").format(_qident(tbl)))
            counts[tbl] = int(cur.fetchone()[0])
    return counts


def validate_warehouse(conn: psycopg.Connection) -> dict[str, Any]:
    """Run all Task 9–12 post-load checks inside PostgreSQL using exact NUMERIC arithmetic."""
    tests: list[dict[str, Any]] = []

    def rec(category: str, name: str, passed: bool, detail: str) -> None:
        tests.append({"category": category, "test": name, "passed": bool(passed), "detail": detail})

    # 1. Row counts across all 20 tables
    counts = fetch_all_row_counts(conn)
    count_rows: list[dict[str, Any]] = []
    for spec in STAGING_LOAD_SPEC:
        tbl = spec["table"]
        exp = spec["expected_rows"]
        act = counts[tbl]
        count_rows.append({"layer": "staging", "table": tbl, "expected_rows": exp, "actual_rows": act, "matched": act == exp})
        rec("row_counts", f"count_{tbl}", act == exp, f"expected={exp}, actual={act}")
    for tbl, exp in DW_EXPECTED_COUNTS.items():
        act = counts[tbl]
        count_rows.append({"layer": "dw", "table": tbl, "expected_rows": exp, "actual_rows": act, "matched": act == exp})
        rec("row_counts", f"count_{tbl}", act == exp, f"expected={exp}, actual={act}")

    # 2. Exact 3-way Financial Reconciliation (CSV vs. staging vs. dw vs. benchmark)
    csv_fin = compute_csv_financial_totals()
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT
                COALESCE(SUM(price), 0)::NUMERIC(14,2),
                COALESCE(SUM(freight_value), 0)::NUMERIC(14,2)
            FROM staging.order_items;
            """
        )
        stg_merch, stg_frt = cur.fetchone()
        cur.execute("SELECT COALESCE(SUM(payment_value), 0)::NUMERIC(14,2) FROM staging.payments;")
        stg_pay = cur.fetchone()[0]

        cur.execute(
            """
            SELECT
                COALESCE(SUM(i.price), 0)::NUMERIC(14,2),
                COALESCE(SUM(i.freight_value), 0)::NUMERIC(14,2)
            FROM staging.order_items i
            JOIN staging.orders o ON o.order_id = i.order_id
            WHERE o.is_delivered = TRUE;
            """
        )
        stg_dgmv, stg_dfrt = cur.fetchone()
        cur.execute(
            """
            SELECT COALESCE(SUM(p.payment_value), 0)::NUMERIC(14,2)
            FROM staging.payments p
            JOIN staging.orders o ON o.order_id = p.order_id
            WHERE o.is_delivered = TRUE;
            """
        )
        stg_dpay = cur.fetchone()[0]

        # DW native-grain financial totals
        cur.execute(
            """
            SELECT
                COALESCE(SUM(price), 0)::NUMERIC(14,2),
                COALESCE(SUM(freight_value), 0)::NUMERIC(14,2)
            FROM dw.fact_order_items;
            """
        )
        dw_merch, dw_frt = cur.fetchone()
        cur.execute("SELECT COALESCE(SUM(payment_value), 0)::NUMERIC(14,2) FROM dw.fact_payments;")
        dw_pay = cur.fetchone()[0]

        cur.execute(
            """
            SELECT
                COALESCE(SUM(price), 0)::NUMERIC(14,2),
                COALESCE(SUM(freight_value), 0)::NUMERIC(14,2)
            FROM dw.fact_order_items
            WHERE order_status = 'delivered';
            """
        )
        dw_dgmv, dw_dfrt = cur.fetchone()
        cur.execute(
            """
            SELECT COALESCE(SUM(payment_value), 0)::NUMERIC(14,2)
            FROM dw.fact_payments
            WHERE order_status = 'delivered';
            """
        )
        dw_dpay = cur.fetchone()[0]

    stg_fin = {
        "all_orders_merchandise": Decimal(stg_merch),
        "all_orders_freight": Decimal(stg_frt),
        "all_orders_payments": Decimal(stg_pay),
        "delivered_gmv": Decimal(stg_dgmv),
        "delivered_freight": Decimal(stg_dfrt),
        "delivered_gross": Decimal(stg_dgmv) + Decimal(stg_dfrt),
        "delivered_payments": Decimal(stg_dpay),
    }
    dw_fin = {
        "all_orders_merchandise": Decimal(dw_merch),
        "all_orders_freight": Decimal(dw_frt),
        "all_orders_payments": Decimal(dw_pay),
        "delivered_gmv": Decimal(dw_dgmv),
        "delivered_freight": Decimal(dw_dfrt),
        "delivered_gross": Decimal(dw_dgmv) + Decimal(dw_dfrt),
        "delivered_payments": Decimal(dw_dpay),
    }

    recon_rows: list[dict[str, Any]] = []
    for metric, bench in FINANCIAL_BENCHMARKS_BRL.items():
        c_val, s_val, d_val = csv_fin[metric], stg_fin[metric], dw_fin[metric]
        diff_cs = s_val - c_val
        diff_sd = d_val - s_val
        diff_db = d_val - bench
        ok = (diff_cs == Decimal("0.00")) and (diff_sd == Decimal("0.00")) and (diff_db == Decimal("0.00"))
        recon_rows.append({
            "metric": metric,
            "csv_brl": f"{c_val:.2f}",
            "staging_brl": f"{s_val:.2f}",
            "dw_brl": f"{d_val:.2f}",
            "benchmark_brl": f"{bench:.2f}",
            "diff_dw_minus_csv": f"{diff_sd + diff_cs:.2f}",
            "diff_dw_minus_benchmark": f"{diff_db:.2f}",
            "reconciled": ok,
        })
        rec("financial_reconciliation", f"recon_{metric}", ok, f"csv={c_val:.2f}, stg={s_val:.2f}, dw={d_val:.2f}, bench={bench:.2f}")

    # 3. Business Observation & Relationship Integrity Checks
    with conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM dw.fact_orders WHERE order_status = 'delivered';")
        b_deliv = int(cur.fetchone()[0])
        cur.execute("SELECT COUNT(DISTINCT customer_unique_id) FROM dw.dim_customers;")
        b_cust_all = int(cur.fetchone()[0])
        cur.execute("SELECT COUNT(DISTINCT customer_unique_id) FROM dw.fact_orders WHERE order_status = 'delivered';")
        b_cust_deliv = int(cur.fetchone()[0])
        cur.execute("SELECT COUNT(*) FROM dw.fact_orders fo WHERE NOT EXISTS (SELECT 1 FROM dw.fact_order_items i WHERE i.order_id = fo.order_id);")
        b_no_items = int(cur.fetchone()[0])
        cur.execute("SELECT COUNT(*) FROM dw.fact_orders fo WHERE NOT EXISTS (SELECT 1 FROM dw.fact_payments p WHERE p.order_id = fo.order_id);")
        b_no_pay = int(cur.fetchone()[0])
        cur.execute("SELECT COUNT(*) FROM dw.fact_orders fo WHERE NOT EXISTS (SELECT 1 FROM dw.fact_reviews r WHERE r.order_id = fo.order_id);")
        b_no_rev = int(cur.fetchone()[0])
        cur.execute("SELECT COUNT(*) FROM dw.fact_orders WHERE is_late_delivery = TRUE;")
        b_late = int(cur.fetchone()[0])
        cur.execute("SELECT COUNT(*) FROM dw.fact_orders WHERE is_eligible_for_delivery_kpi = FALSE AND is_late_delivery IS NOT NULL;")
        b_bad_sla = int(cur.fetchone()[0])
        cur.execute("SELECT COUNT(*) FROM dw.dim_geography WHERE zip_code_prefix !~ '^[0-9]{5}$';")
        b_bad_zip = int(cur.fetchone()[0])
        cur.execute("SELECT COUNT(*) FROM dw.dim_geography WHERE zip_code_prefix LIKE '0%';")
        b_lead_zero_zip = int(cur.fetchone()[0])

        # Verify child facts match parent order attributes identically
        cur.execute(
            """
            SELECT COUNT(*) FROM dw.fact_order_items i
            JOIN dw.fact_orders fo ON fo.order_id = i.order_id
            WHERE i.customer_unique_id <> fo.customer_unique_id
               OR i.order_status <> fo.order_status
               OR i.order_zip_code_prefix <> fo.order_zip_code_prefix
               OR i.purchase_date_key <> fo.purchase_date_key;
            """
        )
        b_child_mismatch = int(cur.fetchone()[0])

    biz_checks = [
        ("delivered_orders", b_deliv, BUSINESS_BENCHMARKS["delivered_orders"]),
        ("unique_persistent_customers", b_cust_all, BUSINESS_BENCHMARKS["unique_persistent_customers"]),
        ("delivered_unique_customers", b_cust_deliv, BUSINESS_BENCHMARKS["delivered_unique_customers"]),
        ("orders_without_items", b_no_items, BUSINESS_BENCHMARKS["orders_without_items"]),
        ("orders_without_payments", b_no_pay, BUSINESS_BENCHMARKS["orders_without_payments"]),
        ("orders_without_reviews", b_no_rev, BUSINESS_BENCHMARKS["orders_without_reviews"]),
        ("late_deliveries_date_only", b_late, BUSINESS_BENCHMARKS["late_deliveries_date_only"]),
    ]
    for name, act, exp in biz_checks:
        rec("business_validation", name, act == exp, f"actual={act}, expected={exp}")

    rec("integrity", "ineligible_orders_null_sla", b_bad_sla == 0, f"violations={b_bad_sla}")
    rec("integrity", "zip_codes_5digit_format", b_bad_zip == 0 and b_lead_zero_zip > 0, f"bad_zips={b_bad_zip}, leading_zero_prefixes={b_lead_zero_zip}")
    rec("integrity", "child_fact_parent_context_match", b_child_mismatch == 0, f"mismatches={b_child_mismatch}")

    # 4. Controlled Fan-Out Prevention Verification (pre-aggregated CTE vs. native grain)
    with conn.cursor() as cur:
        cur.execute(
            """
            WITH items_by_order AS (
                SELECT order_id, SUM(price)::NUMERIC(14,2) AS merch, SUM(freight_value)::NUMERIC(14,2) AS freight
                FROM dw.fact_order_items GROUP BY order_id
            ),
            pays_by_order AS (
                SELECT order_id, SUM(payment_value)::NUMERIC(14,2) AS pay
                FROM dw.fact_payments GROUP BY order_id
            )
            SELECT
                COUNT(*)::integer,
                COALESCE(SUM(i.merch), 0)::NUMERIC(14,2),
                COALESCE(SUM(i.freight), 0)::NUMERIC(14,2),
                COALESCE(SUM(p.pay), 0)::NUMERIC(14,2)
            FROM dw.fact_orders fo
            LEFT JOIN items_by_order i ON i.order_id = fo.order_id
            LEFT JOIN pays_by_order p ON p.order_id = fo.order_id;
            """
        )
        fo_cnt, fo_merch, fo_frt, fo_pay = cur.fetchone()

    cte_ok = (
        fo_cnt == 99441
        and Decimal(fo_merch) == dw_fin["all_orders_merchandise"]
        and Decimal(fo_frt) == dw_fin["all_orders_freight"]
        and Decimal(fo_pay) == dw_fin["all_orders_payments"]
    )
    rec(
        "fanout_prevention",
        "cte_preagg_matches_native_fact_grains",
        cte_ok,
        f"orders={fo_cnt}, merch={fo_merch}, freight={fo_frt}, payments={fo_pay}",
    )

    passed = sum(1 for t in tests if t["passed"])
    failed = len(tests) - passed

    return {
        "overall_passed": failed == 0,
        "tests_total": len(tests),
        "tests_passed": passed,
        "tests_failed": failed,
        "table_row_counts": count_rows,
        "financial_reconciliation": recon_rows,
        "fanout_cte_check": {
            "order_count": fo_cnt,
            "merchandise_brl": f"{Decimal(fo_merch):.2f}",
            "freight_brl": f"{Decimal(fo_frt):.2f}",
            "payments_brl": f"{Decimal(fo_pay):.2f}",
            "passed": cte_ok,
        },
        "tests": tests,
    }


def write_validation_reports(validation: dict[str, Any], counts_path, recon_path, json_path) -> None:
    import json
    counts_path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(validation["table_row_counts"]).to_csv(counts_path, index=False, encoding="utf-8", lineterminator="\n")
    pd.DataFrame(validation["financial_reconciliation"]).to_csv(recon_path, index=False, encoding="utf-8", lineterminator="\n")
    json_path.write_text(json.dumps(validation, indent=2, ensure_ascii=False), encoding="utf-8")
