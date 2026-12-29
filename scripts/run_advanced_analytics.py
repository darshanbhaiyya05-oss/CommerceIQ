"""Single-command Phase 7 advanced analytics deployment, validation, stats & figures runner.

Usage (PowerShell):
    .venv\\Scripts\\python.exe scripts\\run_advanced_analytics.py

Reuses src/database/connection.py secure getpass auth (prompts once).
Deploys all 9 advanced SQL view scripts transactionally, validates 16 assertions,
computes non-parametric statistical tests (Spearman, Mann-Whitney U, rank-biserial
effect size, bootstrap 95% CI), exports aggregated summaries, and generates 12 figures.
"""

from __future__ import annotations

import json
import sys
from decimal import Decimal
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd
import seaborn as sns
from scipy import stats

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from src.database.connection import connect_postgres, load_db_config, resolve_password

ADV_SQL_DIR = PROJECT_ROOT / "database" / "analytics" / "advanced"
REPORT_DIR = PROJECT_ROOT / "reports" / "phase_7"
FIGURE_DIR = REPORT_DIR / "figures"

DEPLOY_SCRIPTS = [
    "01_customer_profile.sql",
    "02_customer_segmentation.sql",
    "03_repeat_purchase.sql",
    "04_cohort_retention.sql",
    "05_category_growth.sql",
    "06_product_concentration.sql",
    "07_regional_diagnostics.sql",
    "08_seller_scorecard.sql",
    "09_delivery_satisfaction.sql",
]

EXPECTED_DELIVERED_GMV = Decimal("13221498.11")

sns.set_theme(style="whitegrid", context="notebook")
plt.rcParams.update({"figure.dpi": 140, "savefig.bbox": "tight", "axes.titlesize": 12.5, "axes.titleweight": "bold"})
PRIMARY = "#1F4E79"
TEAL = "#1B9E77"
ACCENT = "#D95F02"
WARN = "#C0392B"
MUTED = "#6C757D"


def compute_delivery_review_stats(pairs_df: pd.DataFrame) -> dict[str, Any]:
    """Compute non-parametric tests, rank-biserial effect size & bootstrap 95% CI."""
    def _analyze_subset(df: pd.DataFrame, label: str) -> dict[str, Any]:
        ontime = df.loc[~df["is_late_delivery"].astype(bool), "order_avg_review_score"].astype(float).to_numpy()
        late = df.loc[df["is_late_delivery"].astype(bool), "order_avg_review_score"].astype(float).to_numpy()
        delay = df["delay_calendar_days"].astype(float).to_numpy()
        scores = df["order_avg_review_score"].astype(float).to_numpy()

        rho, rho_p = stats.spearmanr(delay, scores)
        u_stat, u_p = stats.mannwhitneyu(ontime, late, alternative="two-sided")
        n1, n2 = len(ontime), len(late)
        # Rank-biserial correlation: r = 1 - (2U)/(n1*n2); positive => on-time ranks higher than late
        rank_biserial = float((2.0 * u_stat) / (n1 * n2) - 1.0)

        rng = np.random.default_rng(42)
        diffs = []
        for _ in range(1000):
            s1 = rng.choice(ontime, size=n1, replace=True)
            s2 = rng.choice(late, size=n2, replace=True)
            diffs.append(float(s1.mean() - s2.mean()))
        ci_low, ci_high = np.percentile(diffs, [2.5, 97.5])

        return {
            "subset": label,
            "n_total_orders": int(len(df)),
            "n_ontime": int(n1),
            "n_late": int(n2),
            "ontime_mean": round(float(ontime.mean()), 4),
            "ontime_median": round(float(np.median(ontime)), 2),
            "late_mean": round(float(late.mean()), 4),
            "late_median": round(float(np.median(late)), 2),
            "mean_diff_ontime_minus_late": round(float(ontime.mean() - late.mean()), 4),
            "bootstrap_95ci_mean_diff": [round(float(ci_low), 4), round(float(ci_high), 4)],
            "spearman_rho_delay_vs_score": round(float(rho), 4),
            "spearman_p_value": float(rho_p),
            "mann_whitney_u": float(u_stat),
            "mann_whitney_p_value": float(u_p),
            "rank_biserial_effect_size_r": round(rank_biserial, 4),
        }

    primary = _analyze_subset(pairs_df, "all_eligible_reviewed_delivered_orders")
    strict_indep = pairs_df[(~pairs_df["has_shared_review_id"].astype(bool)) & (~pairs_df["is_multi_review_order"].astype(bool))]
    # Also 1 order per customer sensitivity check (deterministic)
    one_per_cust = pairs_df.drop_duplicates(subset=["customer_unique_id"], keep="last")
    return {
        "method_note": "Non-parametric tests; delivery delays are associated with lower customer satisfaction (NOT proven causation).",
        "primary_order_weighted": primary,
        "sensitivity_no_shared_or_multi_reviews": _analyze_subset(strict_indep, "excluding_shared_and_multi_reviews"),
        "sensitivity_one_order_per_customer": _analyze_subset(one_per_cust, "one_order_per_customer_unique_id"),
    }


def _query_df(conn, sql_query: str) -> pd.DataFrame:
    with conn.cursor() as cur:
        cur.execute(sql_query)
        cols = [d.name for d in cur.description]
        rows = cur.fetchall()
    return pd.DataFrame(rows, columns=cols)


def generate_phase7_figures(
    seg_df: pd.DataFrame,
    freq_df: pd.DataFrame,
    spend_vals: np.ndarray,
    cohort_df: pd.DataFrame,
    cat_df: pd.DataFrame,
    cat_growth_df: pd.DataFrame,
    reg_df: pd.DataFrame,
    seller_df: pd.DataFrame,
    deliv_days: np.ndarray,
    sat_sum_df: pd.DataFrame,
    rev_mix_df: pd.DataFrame,
) -> list[str]:
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    saved: list[str] = []

    def _save(name: str) -> None:
        plt.savefig(FIGURE_DIR / name)
        plt.close()
        saved.append(name)

    # 1. Segment customer distribution
    fig, ax = plt.subplots(figsize=(9.5, 4.8))
    s = seg_df.iloc[::-1]
    ax.barh(s["customer_segment"], s["customer_count"], color=PRIMARY)
    ax.set_xlabel("Unique Delivered Customers (Count)")
    ax.set_title("1. Modified RFM Customer Segment Distribution (n = 93,358)")
    for i, (cnt, pct) in enumerate(zip(s["customer_count"], s["customer_share_pct"])):
        ax.text(cnt + 600, i, f"{int(cnt):,} ({float(pct):.1f}%)", va="center", fontsize=8.5)
    ax.set_xlim(0, float(s["customer_count"].max()) * 1.25)
    fig.text(0.01, -0.03, "Ref date: 2018-10-18 | Repeat >=2 orders | Recent <=180d | High-Spend >=R$250 (no churn labels).", fontsize=8, color=MUTED)
    _save("01_customer_segment_counts.png")

    # 2. Segment GMV contribution
    fig, ax = plt.subplots(figsize=(9.5, 4.8))
    ax.barh(s["customer_segment"], s["segment_gmv_brl"].astype(float) / 1e6, color=TEAL)
    ax.set_xlabel("Observed Delivered Merchandise GMV (BRL, Millions)")
    ax.set_title("2. Customer Segment GMV Contribution (BRL)")
    for i, (gmv, pct) in enumerate(zip(s["segment_gmv_brl"].astype(float), s["gmv_share_pct"].astype(float))):
        ax.text(gmv / 1e6 + 0.08, i, f"R${gmv/1e6:.2f}M ({pct:.1f}%)", va="center", fontsize=8.5)
    ax.set_xlim(0, float(s["segment_gmv_brl"].astype(float).max()) / 1e6 * 1.28)
    _save("02_customer_segment_gmv.png")

    # 3. Purchase frequency distribution
    fig, ax = plt.subplots(figsize=(8.2, 4.5))
    bars = ax.bar(freq_df["bucket"], freq_df["customers"], color=[PRIMARY, ACCENT, ACCENT, ACCENT])
    ax.set_xlabel("Delivered Orders per Persistent Customer")
    ax.set_ylabel("Customers (Count)")
    ax.set_title("3. Delivered Purchase Frequency Distribution (customer_unique_id)")
    tot = freq_df["customers"].sum()
    for b, v in zip(bars, freq_df["customers"]):
        ax.text(b.get_x() + b.get_width() / 2, v + 1200, f"{int(v):,}\n({100*v/tot:.2f}%)", ha="center", fontsize=8.5)
    ax.set_ylim(0, freq_df["customers"].max() * 1.18)
    _save("03_purchase_frequency.png")

    # 4. Observed customer spend distribution (<= P99)
    p99 = float(np.percentile(spend_vals, 99))
    fig, ax = plt.subplots(figsize=(9.2, 4.5))
    ax.hist(spend_vals[spend_vals <= p99], bins=50, color=PRIMARY, edgecolor="white")
    ax.axvline(float(np.median(spend_vals)), color=ACCENT, linestyle="--", linewidth=1.8, label=f"Median: R${np.median(spend_vals):.2f}")
    ax.axvline(250.0, color=WARN, linestyle=":", linewidth=1.8, label="High-Spend Threshold: R$250")
    ax.set_xlabel("Observed Period Merchandise GMV per Customer (BRL)")
    ax.set_ylabel("Customers (Count)")
    ax.set_title("4. Observed Customer Spending Distribution (Delivered, <= P99)")
    ax.legend(frameon=True)
    fig.text(0.01, -0.03, f"Filter: Delivered customers (n={len(spend_vals):,}); P99=R${p99:.2f}. Observed spend != future CLV.", fontsize=8, color=MUTED)
    _save("04_customer_spend_distribution.png")

    # 5. Cohort retention heatmap (month +1 .. +12; month 0 noted = 100%)
    hm = cohort_df[cohort_df["months_since_first_purchase"].between(1, 12)].pivot(
        index="cohort_year_month", columns="months_since_first_purchase", values="retention_pct"
    ).astype(float)
    fig, ax = plt.subplots(figsize=(11, 6.2))
    sns.heatmap(hm, annot=True, fmt=".2f", cmap="YlGnBu", linewidths=0.4, ax=ax, cbar_kws={"label": "Retention %"})
    ax.set_title("5. Monthly Cohort Retention Heatmap — Months +1 to +12 (%)")
    ax.set_xlabel("Months Since First Observed Delivered Purchase")
    ax.set_ylabel("Cohort Month (Month 0 = 100% Omitted for Color Scale)")
    fig.text(0.01, -0.03, "Blank cells = right-censored beyond 2018-08 (excluded, NOT zero). Avg M+1 retention < 1%.", fontsize=8, color=MUTED)
    _save("05_cohort_retention_heatmap.png")

    # 6. Category Pareto chart (Top 25)
    top25 = cat_df.head(25)
    fig, ax1 = plt.subplots(figsize=(11.5, 5.4))
    xp = np.arange(len(top25))
    ax1.bar(xp, top25["delivered_gmv_brl"].astype(float) / 1e6, color=PRIMARY, label="Category GMV (BRL M)")
    ax1.set_xticks(xp)
    ax1.set_xticklabels(top25["category_english"], rotation=55, ha="right", fontsize=7.8)
    ax1.set_ylabel("Delivered GMV (BRL, Millions)")
    ax2 = ax1.twinx()
    ax2.plot(xp, top25["cumulative_gmv_share_pct"].astype(float), color=ACCENT, marker="o", markersize=3.5, linewidth=2, label="Cumulative %")
    ax2.axhline(80, color=WARN, linestyle="--", linewidth=1.2, label="80% Threshold")
    ax2.set_ylabel("Cumulative GMV Share (%)")
    ax2.set_ylim(0, 105)
    ax2.yaxis.set_major_formatter(mtick.PercentFormatter())
    ax1.set_title("6. Category GMV Pareto Chart (Top 25 Categories)")
    l1, lb1 = ax1.get_legend_handles_labels()
    l2, lb2 = ax2.get_legend_handles_labels()
    ax1.legend(l1 + l2, lb1 + lb2, loc="center right", frameon=True)
    fig.text(0.01, -0.20, "Filter: Delivered orders. Unknown category retained transparently.", fontsize=8, color=MUTED)
    _save("06_category_pareto.png")

    # 7. Category YoY Growth (top 12 by absolute BRL gain, Feb-Aug 2017 vs 2018)
    cg = cat_growth_df.head(12).iloc[::-1]
    fig, ax = plt.subplots(figsize=(10, 5.4))
    ax.barh(cg["category_english"], cg["gmv_yoy_delta_brl"].astype(float) / 1000.0, color=TEAL)
    ax.set_xlabel("YoY Absolute GMV Change (BRL, Thousands)")
    ax.set_title("7. Top 12 Categories by YoY GMV Gain (Feb–Aug 2017 vs. 2018)")
    for i, (d, pct) in enumerate(zip(cg["gmv_yoy_delta_brl"].astype(float), cg["gmv_yoy_growth_pct"])):
        lbl = f"+R${d/1000:.1f}k ({float(pct):.1f}%)" if pd.notna(pct) else f"+R${d/1000:.1f}k (tiny base)"
        ax.text(d / 1000.0 + 4, i, lbl, va="center", fontsize=8)
    ax.set_xlim(0, float(cg["gmv_yoy_delta_brl"].astype(float).max()) / 1000.0 * 1.32)
    _save("07_category_yoy_growth.png")

    # 8. Regional performance comparison (GMV + late rate side by side)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.6))
    rg = reg_df.sort_values("delivered_gmv_brl", ascending=True)
    ax1.barh(rg["macro_region"], rg["delivered_gmv_brl"].astype(float) / 1e6, color=PRIMARY)
    ax1.set_xlabel("Delivered GMV (BRL, Millions)")
    ax1.set_title("Delivered GMV by Region")
    ax2.barh(rg["macro_region"], rg["late_delivery_rate_pct"].astype(float), color=ACCENT)
    ax2.set_xlabel("Late Delivery Rate (%) — Calendar-Date SLA")
    ax2.set_title("Late Delivery Rate by Region")
    fig.suptitle("8. Historical Order-Time Regional Performance (IBGE 5 Regions)", fontweight="bold", y=1.02)
    _save("08_regional_performance.png")

    # 9. Seller GMV concentration curve
    s_sorted = seller_df.sort_values("delivered_gmv_brl", ascending=False).reset_index(drop=True)
    cum_share = 100.0 * s_sorted["delivered_gmv_brl"].astype(float).cumsum() / s_sorted["delivered_gmv_brl"].astype(float).sum()
    pct_sellers = 100.0 * (np.arange(len(s_sorted)) + 1) / len(s_sorted)
    fig, ax = plt.subplots(figsize=(8.8, 4.6))
    ax.plot(pct_sellers, cum_share, color=PRIMARY, linewidth=2.2, label="Observed Lorenz-Style GMV Curve")
    ax.plot([0, 100], [0, 100], linestyle="--", color=MUTED, label="Equal Distribution Line")
    ax.axhline(80, color=WARN, linestyle=":", linewidth=1.2)
    ax.set_xlabel("Cumulative Share of Active Sellers (%)")
    ax.set_ylabel("Cumulative Share of Delivered GMV (%)")
    ax.set_title(f"9. Seller GMV Concentration Curve (n = {len(s_sorted):,} Active Sellers)")
    ax.legend(frameon=True)
    _save("09_seller_concentration.png")

    # 10. Delivery duration distribution
    p99_d = float(np.percentile(deliv_days, 99))
    fig, ax = plt.subplots(figsize=(9.2, 4.5))
    ax.hist(deliv_days[deliv_days <= p99_d], bins=50, color=TEAL, edgecolor="white")
    ax.axvline(float(np.median(deliv_days)), color=ACCENT, linestyle="--", linewidth=1.8, label=f"Median: {np.median(deliv_days):.1f}d")
    ax.axvline(float(np.mean(deliv_days)), color=WARN, linestyle=":", linewidth=1.8, label=f"Mean: {np.mean(deliv_days):.1f}d")
    ax.set_xlabel("Delivery Duration (Days, Purchase to Customer)")
    ax.set_ylabel("Eligible Delivered Orders")
    ax.set_title(f"10. Delivery Duration Distribution (n = {len(deliv_days):,}, <= P99)")
    ax.legend(frameon=True)
    _save("10_delivery_duration.png")

    # 11. On-time vs late avg review score comparison
    fig, ax = plt.subplots(figsize=(7.5, 4.6))
    bars = ax.bar(sat_sum_df["delivery_group"], sat_sum_df["avg_review_score_order_weighted"].astype(float), color=[TEAL, WARN], width=0.55)
    ax.set_ylabel("Order-Weighted Avg Review Score (1–5)")
    ax.set_ylim(0, 5.2)
    ax.set_title("11. Avg Review Score: On-Time vs. Late (Association Only)")
    for b, v, n in zip(bars, sat_sum_df["avg_review_score_order_weighted"].astype(float), sat_sum_df["reviewed_orders_order_grain"]):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.12, f"{v:.2f}\n(n={int(n):,})", ha="center", fontsize=9)
    fig.text(0.01, -0.03, "Calendar-date SLA; eligible reviewed delivered orders. Association != causation.", fontsize=8, color=MUTED)
    _save("11_ontime_vs_late_avg_score.png")

    # 12. Review-score distribution by delivery performance
    ct = pd.crosstab(rev_mix_df["delivery_group"], rev_mix_df["score_bucket"], normalize="index") * 100.0
    fig, ax = plt.subplots(figsize=(9, 4.8))
    ct.plot(kind="bar", ax=ax, color=[WARN, "#E67E22", "#F1C40F", "#52BE80", TEAL], width=0.65)
    ax.set_ylabel("Share of Orders Within Group (%)")
    ax.set_xticklabels(ax.get_xticklabels(), rotation=0)
    ax.yaxis.set_major_formatter(mtick.PercentFormatter())
    ax.set_title("12. Rounded Review Score Mix: On-Time vs. Late Delivered Orders")
    ax.legend(title="Score", ncol=5, loc="upper center", bbox_to_anchor=(0.5, 1.02))
    _save("12_review_mix_by_delivery.png")

    return saved


def main() -> int:
    cfg = load_db_config()
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    tests: list[dict[str, Any]] = []

    def rec(cat: str, name: str, passed: bool, detail: str) -> None:
        tests.append({"category": cat, "test": name, "passed": bool(passed), "detail": detail})

    try:
        password = resolve_password(cfg, allow_prompt=True)
        print(f"[1/6] Connecting to {cfg.safe_summary()} ...")
        with connect_postgres(cfg, password=password, autocommit=False) as conn:
            # Verify Phase 6 intact before deploying Phase 7
            with conn.cursor() as cur:
                cur.execute("SELECT total_orders, delivered_merchandise_gmv_brl FROM analytics.v_executive_kpis;")
                p6_ord, p6_gmv = cur.fetchone()
                rec("phase6_baseline", "phase6_kpis_unchanged", p6_ord == 99441 and Decimal(p6_gmv) == EXPECTED_DELIVERED_GMV, f"orders={p6_ord}, gmv={p6_gmv}")

                print("[2/6] Deploying 9 Phase 7 advanced SQL scripts ...")
                for fname in DEPLOY_SCRIPTS:
                    cur.execute((ADV_SQL_DIR / fname).read_text(encoding="utf-8"))
                    print(f"      Deployed {fname}")

            print("[3/6] Running Phase 7 validation assertions ...")
            with conn.cursor() as cur:
                cur.execute("SELECT COUNT(*), COUNT(*) FILTER (WHERE is_repeat_by_order_id), SUM(observed_gmv_brl)::NUMERIC(14,2) FROM analytics.v_customer_profile;")
                cp_n, cp_rep, cp_gmv = cur.fetchone()
                rec("customer", "v_customer_profile_count_93358", cp_n == 93358, f"actual={cp_n}")
                rec("customer", "repeat_customers_order_id_2801", cp_rep == 2801, f"actual={cp_rep}")
                rec("customer", "customer_gmv_matches_delivered_gmv", Decimal(cp_gmv) == EXPECTED_DELIVERED_GMV, f"actual={cp_gmv}")

                cur.execute("SELECT SUM(customer_count), SUM(segment_gmv_brl)::NUMERIC(14,2) FROM analytics.v_customer_segment_summary;")
                seg_n, seg_gmv = cur.fetchone()
                rec("segmentation", "segments_complete_exclusive_93358", seg_n == 93358, f"actual={seg_n}")
                rec("segmentation", "segments_gmv_reconciled", Decimal(seg_gmv) == EXPECTED_DELIVERED_GMV, f"actual={seg_gmv}")

                cur.execute("SELECT COUNT(*), COUNT(*) FILTER (WHERE retention_pct <> 100.000) FROM analytics.v_customer_cohort_retention WHERE months_since_first_purchase = 0;")
                m0_cnt, m0_bad = cur.fetchone()
                rec("cohort", "month0_retention_all_100pct", m0_cnt == 19 and m0_bad == 0, f"month0_rows={m0_cnt}, bad={m0_bad}")

                cur.execute("SELECT COUNT(*) FROM analytics.v_customer_cohort_retention WHERE activity_month > DATE '2018-08-01';")
                fut_cells = int(cur.fetchone()[0])
                rec("cohort", "no_right_censored_future_cells", fut_cells == 0, f"future_cells={fut_cells}")

                cur.execute("SELECT SUM(delivered_gmv_brl)::NUMERIC(14,2) FROM analytics.v_seller_scorecard;")
                sel_gmv = Decimal(cur.fetchone()[0])
                rec("seller", "seller_scorecard_gmv_reconciled", sel_gmv == EXPECTED_DELIVERED_GMV, f"actual={sel_gmv}")

                cur.execute("SELECT SUM(delivered_gmv_brl)::NUMERIC(14,2) FROM analytics.v_regional_diagnostics;")
                reg_gmv = Decimal(cur.fetchone()[0])
                rec("regional", "regional_diagnostics_gmv_reconciled", reg_gmv == EXPECTED_DELIVERED_GMV, f"actual={reg_gmv}")

                cur.execute("SELECT entities_for_80pct_gmv FROM analytics.v_product_concentration_summary WHERE entity_level = 'category';")
                cat80 = int(cur.fetchone()[0])
                rec("product", "pareto_categories_80pct_verified", cat80 == 18, f"categories_for_80pct={cat80}")

                cur.execute("SELECT COUNT(*) FROM analytics.v_category_growth WHERE gmv_yoy_growth_pct IS NOT NULL AND is_tiny_2017_baseline = TRUE;")
                tiny_leak = int(cur.fetchone()[0])
                rec("product", "tiny_2017_baseline_growth_suppressed", tiny_leak == 0, f"leaks={tiny_leak}")

                cur.execute("SELECT COUNT(*) FROM analytics.v_delivery_review_pairs;")
                drp_n = int(cur.fetchone()[0])
                rec("delivery_reviews", "delivery_review_pairs_non_empty", drp_n > 90000, f"n={drp_n}")

                # Confirm repeat_purchase_summary matches 2801
                cur.execute("SELECT repeat_customers_by_order_id FROM analytics.v_repeat_purchase_summary;")
                rps_rep = int(cur.fetchone()[0])
                rec("customer", "repeat_summary_matches_2801", rps_rep == 2801, f"actual={rps_rep}")

                # Confirm seller single-seller subset <= total delivered orders
                cur.execute("SELECT COUNT(*) FROM analytics.v_seller_scorecard WHERE single_seller_delivered_orders > distinct_delivered_orders;")
                ss_bad = int(cur.fetchone()[0])
                rec("seller", "single_seller_subset_valid", ss_bad == 0, f"violations={ss_bad}")

                # Re-verify Phase 6 executive KPI unchanged
                cur.execute("SELECT total_orders, delivered_merchandise_gmv_brl FROM analytics.v_executive_kpis;")
                p6_ord2, p6_gmv2 = cur.fetchone()
                rec("phase6_baseline", "phase6_unchanged_post_deploy", p6_ord2 == 99441 and Decimal(p6_gmv2) == EXPECTED_DELIVERED_GMV, f"orders={p6_ord2}, gmv={p6_gmv2}")

            passed = sum(1 for t in tests if t["passed"])
            failed = len(tests) - passed
            if failed > 0:
                conn.rollback()
                (REPORT_DIR / "VALIDATION_RESULTS.json").write_text(json.dumps({"overall_passed": False, "tests_passed": passed, "tests_failed": failed, "tests": tests}, indent=2), encoding="utf-8")
                print(f"[ERROR] {failed} validation check(s) failed — rolled back!")
                return 1

            print("[4/6] Exporting aggregated analytical summaries ...")
            seg_df = _query_df(conn, "SELECT * FROM analytics.v_customer_segment_summary;")
            rep_df = _query_df(conn, "SELECT * FROM analytics.v_repeat_purchase_summary;")
            cohort_df = _query_df(conn, "SELECT * FROM analytics.v_customer_cohort_retention;")
            cat_df = _query_df(conn, "SELECT * FROM analytics.v_category_performance;")
            cat_growth_df = _query_df(conn, "SELECT * FROM analytics.v_category_growth;")
            conc_df = _query_df(conn, "SELECT * FROM analytics.v_product_concentration_summary;")
            reg_df = _query_df(conn, "SELECT * FROM analytics.v_regional_diagnostics;")
            seller_df = _query_df(conn, "SELECT * FROM analytics.v_seller_scorecard;")
            sat_sum_df = _query_df(conn, "SELECT * FROM analytics.v_delivery_satisfaction_summary;")
            pairs_df = _query_df(conn, "SELECT * FROM analytics.v_delivery_review_pairs;")
            cust_vals_df = _query_df(conn, "SELECT delivered_orders, observed_gmv_brl FROM analytics.v_customer_profile;")
            deliv_dur_df = _query_df(conn, "SELECT delivery_duration_days FROM dw.fact_orders WHERE is_eligible_for_delivery_kpi = TRUE;")

            conn.commit()
            print(f"[5/6] COMMITTED! Validation passed: {passed}/{len(tests)} checks.")

        # Compute statistics & generate figures (local memory, zero raw dumps saved!)
        print("[6/6] Computing statistical tests & generating 12 Phase 7 figures ...")
        stats_res = compute_delivery_review_stats(pairs_df)

        seg_df.to_csv(REPORT_DIR / "CUSTOMER_SEGMENT_SUMMARY.csv", index=False, encoding="utf-8", lineterminator="\n")
        rep_df.to_csv(REPORT_DIR / "REPEAT_PURCHASE_SUMMARY.csv", index=False, encoding="utf-8", lineterminator="\n")
        cohort_df.to_csv(REPORT_DIR / "COHORT_RETENTION.csv", index=False, encoding="utf-8", lineterminator="\n")
        cat_growth_df.to_csv(REPORT_DIR / "CATEGORY_GROWTH.csv", index=False, encoding="utf-8", lineterminator="\n")
        conc_df.to_csv(REPORT_DIR / "PRODUCT_CONCENTRATION.csv", index=False, encoding="utf-8", lineterminator="\n")
        reg_df.to_csv(REPORT_DIR / "REGIONAL_DIAGNOSTICS.csv", index=False, encoding="utf-8", lineterminator="\n")
        seller_df.head(50).to_csv(REPORT_DIR / "SELLER_SCORECARD_TOP50.csv", index=False, encoding="utf-8", lineterminator="\n")
        sat_sum_df.to_csv(REPORT_DIR / "DELIVERY_SATISFACTION_SUMMARY.csv", index=False, encoding="utf-8", lineterminator="\n")
        (REPORT_DIR / "STATISTICAL_RESULTS.json").write_text(json.dumps(stats_res, indent=2, ensure_ascii=False), encoding="utf-8")
        (REPORT_DIR / "VALIDATION_RESULTS.json").write_text(json.dumps({
            "overall_passed": True, "tests_total": len(tests), "tests_passed": passed, "tests_failed": 0, "tests": tests
        }, indent=2, ensure_ascii=False), encoding="utf-8")

        freq_df = pd.DataFrame({
            "bucket": ["1", "2", "3", "4+"],
            "customers": [
                int((cust_vals_df["delivered_orders"] == 1).sum()),
                int((cust_vals_df["delivered_orders"] == 2).sum()),
                int((cust_vals_df["delivered_orders"] == 3).sum()),
                int((cust_vals_df["delivered_orders"] >= 4).sum()),
            ],
        })
        rev_mix_df = pd.DataFrame({
            "delivery_group": np.where(pairs_df["is_late_delivery"].astype(bool), "Late Delivery", "On-Time / Early"),
            "score_bucket": pairs_df["order_avg_review_score"].astype(float).round().astype(int).clip(1, 5),
        })
        figs = generate_phase7_figures(
            seg_df, freq_df, cust_vals_df["observed_gmv_brl"].astype(float).to_numpy(),
            cohort_df, cat_df, cat_growth_df, reg_df, seller_df,
            deliv_dur_df["delivery_duration_days"].astype(float).to_numpy(),
            sat_sum_df, rev_mix_df,
        )
        print(f"Generated {len(figs)} figures and exported all aggregated summaries to {REPORT_DIR}")
        print("Primary Stats:", json.dumps(stats_res["primary_order_weighted"], indent=2))
        return 0

    except Exception as exc:
        print(f"\n[ERROR] Phase 7 failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
