"""Single-command Phase 6 deployment, validation, and EXPLAIN benchmarking runner.

Usage (PowerShell):
    .venv\\Scripts\\python.exe scripts\\run_analytics.py

Reuses src/database/connection.py secure interactive getpass auth (prompts once).
Runs all CREATE OR REPLACE VIEW scripts in one transaction, validates KPIs against
Phase 5 benchmarks, benchmarks representative read-only queries with
EXPLAIN (ANALYZE, BUFFERS), and exports reports/phase_6/* artifacts.
"""

from __future__ import annotations

import json
import sys
import time
from decimal import Decimal
from pathlib import Path
from typing import Any

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from src.database.connection import connect_postgres, load_db_config, resolve_password
from src.etl.validators import verify_schema_and_tables

ANALYTICS_SQL_DIR = PROJECT_ROOT / "database" / "analytics"
REPORT_DIR = PROJECT_ROOT / "reports" / "phase_6"

DEPLOY_SCRIPTS = [
    "01_order_summary.sql",
    "02_executive_kpis.sql",
    "03_sales_growth.sql",
    "04_product_category.sql",
    "05_regional_analytics.sql",
    "06_payment_analytics.sql",
    "07_seller_delivery.sql",
    "08_review_analytics.sql",
    "09_financial_reconciliation.sql",
]

BENCHMARK_EXACT: dict[str, Any] = {
    "total_orders": 99441,
    "delivered_orders": 96478,
    "canceled_orders": 625,
    "unavailable_orders": 609,
    "total_unique_customers": 96096,
    "delivered_unique_customers": 93358,
    "delivered_merchandise_gmv_brl": Decimal("13221498.11"),
    "delivered_freight_brl": Decimal("2198275.64"),
    "delivered_gross_order_value_brl": Decimal("15419773.75"),
    "delivered_recorded_payments_brl": Decimal("15422461.77"),
    "all_orders_merchandise_brl": Decimal("13591643.70"),
    "all_orders_freight_brl": Decimal("2251909.54"),
    "all_orders_recorded_payments_brl": Decimal("16008872.12"),
    "delivered_aov_gmv_brl": Decimal("137.04"),
    "delivered_repeat_customers": 2801,
    "delivered_repeat_purchase_rate_pct": Decimal("3.00"),
    "sla_eligible_orders": 96470,
    "late_delivered_orders": 6534,
    "late_delivery_rate_pct": Decimal("6.77"),
}

EXPLAIN_QUERIES = [
    ("executive_kpis", "SELECT * FROM analytics.v_executive_kpis"),
    ("monthly_growth", "SELECT * FROM analytics.v_monthly_growth"),
    ("category_pareto", "SELECT * FROM analytics.v_category_performance"),
    ("regional_performance", "SELECT * FROM analytics.v_regional_performance"),
    ("seller_top50", "SELECT * FROM analytics.v_seller_performance WHERE gmv_rank <= 50"),
    ("payment_performance", "SELECT * FROM analytics.v_payment_performance"),
    ("review_summary", "SELECT * FROM analytics.v_review_summary_metrics"),
    ("reconciliation_buckets", "SELECT reconciliation_status, COUNT(*) FROM analytics.v_payment_reconciliation GROUP BY reconciliation_status"),
]


def _val_to_str(val: Any) -> str:
    if val is None:
        return ""
    if isinstance(val, Decimal):
        return f"{val:.2f}" if val.as_tuple().exponent >= -2 else str(val)
    return str(val)


def run_explain_benchmarks(conn) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with conn.cursor() as cur:
        for name, query in EXPLAIN_QUERIES:
            t0 = time.perf_counter()
            cur.execute(f"EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) {query};")
            plan_json = cur.fetchone()[0][0]
            wall_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            plan = plan_json["Plan"]
            plan_text = json.dumps(plan)
            rows.append({
                "query_name": name,
                "planning_time_ms": round(float(plan_json.get("Planning Time", 0.0)), 2),
                "execution_time_ms": round(float(plan_json.get("Execution Time", 0.0)), 2),
                "wall_time_ms": wall_ms,
                "top_node_type": plan.get("Node Type", ""),
                "shared_hit_blocks": int(plan.get("Shared Hit Blocks", 0)),
                "shared_read_blocks": int(plan.get("Shared Read Blocks", 0)),
                "has_seq_scan": "Seq Scan" in plan_text,
                "has_index_scan": ("Index Scan" in plan_text) or ("Index Only Scan" in plan_text) or ("Bitmap Index Scan" in plan_text),
            })
    return rows


def main() -> int:
    cfg = load_db_config()
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    tests: list[dict[str, Any]] = []

    def rec(cat: str, name: str, passed: bool, detail: str) -> None:
        tests.append({"category": cat, "test": name, "passed": bool(passed), "detail": detail})

    try:
        password = resolve_password(cfg, allow_prompt=True)
        print(f"[1/5] Connecting to {cfg.safe_summary()} ...")
        with connect_postgres(cfg, password=password, autocommit=False) as conn:
            schema_info = verify_schema_and_tables(conn)
            print(f"[2/5] Warehouse verified ({schema_info['table_count']} base tables). Deploying 9 SQL scripts ...")

            with conn.cursor() as cur:
                for fname in DEPLOY_SCRIPTS:
                    sql_text = (ANALYTICS_SQL_DIR / fname).read_text(encoding="utf-8")
                    cur.execute(sql_text)
                    print(f"      Deployed {fname}")

            # Read back v_executive_kpis and validate every mandatory KPI
            print("[3/5] Validating analytical views against Phase 5 benchmarks ...")
            with conn.cursor() as cur:
                cur.execute("SELECT COUNT(*), COUNT(DISTINCT order_id) FROM analytics.v_order_summary;")
                os_rows, os_uniq = cur.fetchone()
                rec("grain", "v_order_summary_unique_99441", os_rows == 99441 and os_uniq == 99441, f"rows={os_rows}, distinct={os_uniq}")

                cur.execute("SELECT * FROM analytics.v_executive_kpis;")
                exec_cols = [d.name for d in cur.description]
                exec_vals = cur.fetchone()
                exec_map = dict(zip(exec_cols, exec_vals))

                cur.execute("SELECT COUNT(*) FROM analytics.v_monthly_sales WHERE is_missing_coverage_month = TRUE AND year_month = '2016-11';")
                miss_nov = int(cur.fetchone()[0])
                rec("temporal", "missing_2016_11_flagged", miss_nov == 1, f"flagged_2016_11_rows={miss_nov}")

                cur.execute("SELECT COUNT(*) FROM analytics.v_monthly_growth;")
                mg_rows = int(cur.fetchone()[0])
                rec("temporal", "v_monthly_growth_19_complete_months", mg_rows == 19, f"rows={mg_rows}")

                cur.execute("SELECT COUNT(*) FROM analytics.v_monthly_growth WHERE yoy_gmv_growth_pct IS NOT NULL;")
                yoy_rows = int(cur.fetchone()[0])
                rec("temporal", "yoy_exact_7_comparable_months", yoy_rows == 7, f"yoy_non_null_months={yoy_rows}")

                cur.execute("SELECT SUM(delivered_gmv_brl)::NUMERIC(14,2) FROM analytics.v_category_performance;")
                cat_gmv = Decimal(cur.fetchone()[0])
                rec("reconciliation", "category_gmv_matches_delivered_gmv", cat_gmv == Decimal("13221498.11"), f"category_sum={cat_gmv:.2f}")

                cur.execute("SELECT SUM(delivered_gmv_brl)::NUMERIC(14,2) FROM analytics.v_regional_performance;")
                reg_gmv = Decimal(cur.fetchone()[0])
                rec("reconciliation", "regional_gmv_matches_delivered_gmv", reg_gmv == Decimal("13221498.11"), f"regional_sum={reg_gmv:.2f}")

                cur.execute("SELECT SUM(total_recorded_payment_brl)::NUMERIC(14,2) FROM analytics.v_payment_performance;")
                pay_sum = Decimal(cur.fetchone()[0])
                rec("reconciliation", "payment_view_matches_all_payments", pay_sum == Decimal("16008872.12"), f"payment_sum={pay_sum:.2f}")

                cur.execute("SELECT COUNT(*) FROM analytics.v_payment_reconciliation;")
                rec_rows = int(cur.fetchone()[0])
                rec("grain", "v_payment_reconciliation_99441", rec_rows == 99441, f"rows={rec_rows}")

                cur.execute("SELECT COUNT(*) FROM analytics.v_payment_reconciliation WHERE is_missing_payment = TRUE AND recorded_payment_value IS NULL;")
                miss_pay = int(cur.fetchone()[0])
                rec("null_handling", "missing_payment_distinguished_from_zero", miss_pay == 1, f"missing_payment_null_rows={miss_pay}")

                cur.execute("SELECT SUM(delivered_gmv_brl)::NUMERIC(14,2) FROM analytics.v_seller_performance;")
                sell_gmv = Decimal(cur.fetchone()[0])
                rec("reconciliation", "seller_gmv_matches_delivered_gmv", sell_gmv == Decimal("13221498.11"), f"seller_sum={sell_gmv:.2f}")

                # Check historical geography preserved on v_order_summary vs dim_customers
                cur.execute("SELECT COUNT(*) FROM analytics.v_order_summary WHERE order_state IS NULL OR order_macro_region IS NULL;")
                null_geo = int(cur.fetchone()[0])
                rec("geography", "historical_order_geography_non_null", null_geo == 0, f"null_rows={null_geo}")

                # Check executive KPI exact benchmark matches
                recon_rows = []
                for k, expected in BENCHMARK_EXACT.items():
                    actual = exec_map[k]
                    ok = (Decimal(str(actual)) == Decimal(str(expected)))
                    recon_rows.append({
                        "kpi": k,
                        "expected": _val_to_str(expected),
                        "actual": _val_to_str(actual),
                        "matched": ok,
                    })
                    rec("kpi_benchmark", f"exec_{k}", ok, f"actual={_val_to_str(actual)}, expected={_val_to_str(expected)}")

            passed = sum(1 for t in tests if t["passed"])
            failed = len(tests) - passed
            if failed > 0:
                conn.rollback()
                print(f"[ERROR] {failed} validation check(s) failed — rolled back!")
                for t in tests:
                    if not t["passed"]:
                        print(f"  [FAIL] {t['category']} :: {t['test']} -> {t['detail']}")
                (REPORT_DIR / "VALIDATION_RESULTS.json").write_text(
                    json.dumps({"overall_passed": False, "tests_passed": passed, "tests_failed": failed, "tests": tests}, indent=2),
                    encoding="utf-8",
                )
                return 1

            # Run EXPLAIN (ANALYZE, BUFFERS) read-only benchmarks before commit
            print("[4/5] Running EXPLAIN (ANALYZE, BUFFERS) query benchmarks ...")
            perf_rows = run_explain_benchmarks(conn)

            conn.commit()
            print(f"[5/5] COMMITTED! Validation passed: {passed}/{len(tests)} checks.")

        # Export Phase 6 CSV/JSON reports
        kpi_df = pd.DataFrame([{"kpi": k, "value": _val_to_str(v)} for k, v in exec_map.items()])
        kpi_df.to_csv(REPORT_DIR / "KPI_RESULTS.csv", index=False, encoding="utf-8", lineterminator="\n")
        pd.DataFrame(recon_rows).to_csv(REPORT_DIR / "KPI_RECONCILIATION.csv", index=False, encoding="utf-8", lineterminator="\n")
        pd.DataFrame(perf_rows).to_csv(REPORT_DIR / "QUERY_PERFORMANCE.csv", index=False, encoding="utf-8", lineterminator="\n")
        (REPORT_DIR / "VALIDATION_RESULTS.json").write_text(
            json.dumps({
                "overall_passed": True,
                "tests_total": len(tests),
                "tests_passed": passed,
                "tests_failed": 0,
                "tests": tests,
            }, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        print(f"\nReports written to: {REPORT_DIR}")
        return 0

    except Exception as exc:
        print(f"\n[ERROR] Analytics deployment failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
