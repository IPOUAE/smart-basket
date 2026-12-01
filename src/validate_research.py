"""Compare the dashboard with independent SQLite queries and saved SQL exports."""
import argparse
import csv
import json
from math import isclose
from numbers import Real
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

import pandas as pd
from pandas.testing import assert_frame_equal

from src.content_validation import compare_table
from src.contracts import source_paths
from src.safe_paths import checked_output, new_file
from src.queries import load_queries, open_readonly, parameters

from dashboard.basket_data import (
    END, RAW, ROOT, START, basket_distribution, cross_selling_candidates, delivery_review_phases, delivery_summary, filter_pairs,
    load_customer_data, load_research_data, pilot_candidates, recommendation_directions,
)


def sorted_by(frame, keys):
    return frame.sort_values(keys).reset_index(drop=True)


def validate(database=ROOT / "database" / "smart_basket.db", historical=ROOT / "results"):
    data = load_research_data()
    queries = load_queries()
    params = parameters()
    checks = []

    def compare(label, observed, expected, *, atol=0, rtol=0):
        try:
            if isinstance(observed, pd.DataFrame):
                assert_frame_equal(observed, expected, check_dtype=False, check_exact=False, atol=atol, rtol=rtol)
                observed, expected = f"{len(observed):,} rows", f"{len(expected):,} rows"
            else:
                matched = isclose(observed, expected, abs_tol=atol, rel_tol=rtol) if (
                    isinstance(observed, Real) and isinstance(expected, Real)
                ) else observed == expected
                if not matched:
                    raise AssertionError(f"Observed {observed!r}, expected {expected!r}")
            checks.append({"check": label, "status": "pass", "observed": observed, "expected": expected})
        except AssertionError as error:
            checks.append({"check": label, "status": "fail", "detail": str(error)})

    with closing(open_readonly(database)) as db:
        db.execute("BEGIN")
        compare("SQLite quick_check", db.execute("PRAGMA quick_check").fetchone()[0], "ok")
        compare("SQLite declared foreign key violations", len(db.execute("PRAGMA foreign_key_check").fetchall()), 0)
        for name, path in source_paths(RAW).items():
            columns, expected_columns, observed, expected = compare_table(db, name, path)
            compare(f"Raw schema matches SQLite · {name}", columns, expected_columns)
            if observed is not None:
                compare(f"Raw row counts match SQLite · {name}", observed[0], expected[0])
                compare(f"Raw content fingerprint matches SQLite · {name}", observed[1], expected[1])
        if any(check["status"] == "fail" and check["check"].startswith("Raw schema") for check in checks):
            return {"checks": checks}
        sql = {name: pd.read_sql_query(query.sql, db, params=params)
               for name, query in queries.items()}

    integrity = sql["integrity"].iloc[0].to_dict()
    for name in ("unique_orders", "unique_item_keys", "unique_products", "unique_translation_keys", "unique_payment_keys"):
        compare(name, int(integrity[name]), 1)
    for name in ("orphan_orders", "orphan_products", "orphan_review_rows", "invalid_purchase_timestamps"):
        compare(name, int(integrity[name]), 0)

    def read_export(n):
        candidates = sorted(Path(historical).glob(f"{n:02}_*.csv"))
        if len(candidates) != 1:
            raise ValueError(f"Expected exactly one historical export {n:02}; found {len(candidates)}.")
        return pd.read_csv(candidates[0])

    has_history = historical is not None and Path(historical).is_dir()
    if not has_history:
        checks.append({"check": "Archived CSV comparisons", "status": "skip",
                       "detail": "Optional local historical exports are unavailable."})

    series = data.monthly.assign(month=data.monthly["month"].dt.strftime("%Y-%m"))[["month", "orders"]]
    compare("20 months of all-order counts · SQL", series, sql["monthly_orders"])
    if has_history:
        export_11 = read_export(11).query("'2017-01' <= month <= '2018-08'").rename(columns={"total_orders": "orders"})
        compare("20 months of all-order counts · export 11", series, export_11.reset_index(drop=True))
        lag = read_export(12).query("'2017-02' <= month <= '2018-08'").reset_index(drop=True)
        compare("MoM growth · export 12",
                data.monthly.loc[1:, ["growth"]].reset_index(drop=True),
                (lag["total_orders"] / lag["previous_orders"] - 1).to_frame("growth"), atol=1e-14)
    growth_cols = ["month", "orders", "previous", "year_ago", "growth", "yoy"]
    growth = data.monthly.assign(month=series["month"])[growth_cols]
    compare("All MoM and YoY values including unavailable baselines · SQL", growth, sql["growth"], atol=1e-14)
    status = sorted_by(data.status[["status", "orders"]], "status")
    compare("All-status counts · SQL", status, sql["status"])
    if has_history:
        exp20 = read_export(20).rename(columns={"order_status": "status", "total_orders": "orders"})
        compare("All-status counts · export 20", status, sorted_by(exp20, "status"))
        compare("All-order denominator · export 21", int(status.orders.sum()), int(read_export(21).total_orders.iloc[0]))
        compare("Canceled orders · export 21", int(status.set_index("status")["orders"].get("canceled", 0)),
                int(read_export(21).canceled_orders.iloc[0]))
    status_counts = status.set_index("status")["orders"]
    sql_status = sql["status"].set_index("status")["orders"]
    for key in ("delivered", "canceled"):
        compare(f"{key} rate · SQL", float(status_counts.get(key, 0) / status_counts.sum()),
                float(sql_status.get(key, 0) / sql_status.sum()), atol=1e-14)
    compare("Peak order count", int(series.orders.max()), 7544)
    compare("Peak order month", series.loc[series.orders.idxmax(), "month"], "2017-11")

    sales = data.sales.assign(month=data.sales["month"].dt.strftime("%Y-%m"))
    compare("Monthly delivered merchandise cent totals and orders · SQL",
            sales[["month", "value_cents", "orders"]], sql["monthly_sales"][["month", "value_cents", "orders"]])
    cols = ["category_code", "value_cents", "item_lines", "orders"]
    category_sales = data.categories.rename(columns={"product_category_name": "category_code"})
    compare("Per-category BRL, lines and delivered orders · SQL", sorted_by(category_sales[cols], "category_code"),
            sorted_by(sql["category_sales"][cols], "category_code"))
    cols = ["product_id", "value_cents", "item_lines", "orders"]
    compare("Per-product BRL, lines and delivered orders · SQL", sorted_by(data.products[cols], "product_id"),
            sorted_by(sql["product_sales"][cols], "product_id"))
    if has_history:
        compare("Delivered merchandise value in cents · export 49", int(data.sales.value_cents.sum()),
                round(read_export(49).set_index("metric").value["total_product_revenue"] * 100))
    compare("Delivered merchandise category allocation in cents", int(data.categories.value_cents.sum()), int(data.sales.value_cents.sum()))

    revenue = int(sql["monthly_sales"].value_cents.sum())
    if has_history:
        metrics_49 = read_export(49).set_index("metric")["value"]
        compare("Average merchandise value per eligible basket · export 49",
                round(float(data.sales.value_cents.sum() / data.sales.orders.sum() / 100), 2),
                float(metrics_49["average_basket_value"]))
    for label, observed, expected, top in (
        ("category", data.categories, sql["category_sales"], 5),
        ("product", data.products, sql["product_sales"], 10),
    ):
        compare(f"Shares reconcile for every {label}", float(observed.share.sum()), 1, atol=1e-12)
        compare(f"Top {top} {label} share · SQL", float(observed.head(top).share.sum()),
                float(expected.nlargest(top, "value_cents").value_cents.sum() / revenue), atol=1e-14)
    compare("Per-order basket size · SQL", data.baskets.sort_index().reset_index(), sql["baskets"])
    if has_history:
        basket_counts = data.baskets.unique_products.value_counts().sort_index()
        export_39 = read_export(39).set_index("product_count").number_of_orders.sort_index()
        compare("Distinct-product distribution · export 39",
                pd.DataFrame({"orders": basket_counts.to_numpy(), "size": basket_counts.index}),
                pd.DataFrame({"orders": export_39.to_numpy(), "size": export_39.index}))
    for measure in ("units", "unique_products"):
        dist = basket_distribution(data.baskets, measure)
        compare(f"{measure} bin counts reconcile", int(dist.orders.sum()), len(data.baskets))
        expected_bins = sql["basket_bins"].query("measure == @measure").reset_index(drop=True)
        compare(f"{measure} bin-by-bin counts and shares · SQL", dist[["size", "orders", "share"]],
                expected_bins[["size", "orders", "share"]], atol=1e-14)
        compare(f"{measure} bin shares sum to 100%", round(float(dist.share.sum()), 12), 1)
    compare("Eligible basket count · SQL", len(data.baskets), len(sql["baskets"]))
    for label, column in (("Item lines", "units"), ("Distinct product IDs", "unique_products")):
        compare(f"{label} per basket · SQL", float(data.baskets[column].mean()), float(sql["baskets"][column].mean()), atol=1e-14)
    if has_history:
        compare("Multi-product baskets · export 47", int(data.baskets.unique_products.gt(1).sum()),
                int(read_export(47).multi_product_baskets.iloc[0]))

    pair_keys = ["item_a", "item_b"]
    for key, pairs in (("product_associations", data.product_pairs), ("category_associations", data.category_pairs)):
        cols = list(sql[key].columns)
        compare(f"Every pair and metric · SQLite {key}", sorted_by(pairs[cols], pair_keys),
                sorted_by(sql[key], pair_keys), atol=1e-10, rtol=1e-12)
        compare(f"Canonical pairs · {key}", int((pairs.item_a.lt(pairs.item_b) & ~pairs.duplicated(pair_keys)).sum()), len(pairs))
    product, category = data.product_pairs, data.category_pairs
    if has_history:
        for num, col, ref_col, factor, tolerance in (
            (33, "support", "support_pct", 100, .00005001),
            (35, "lift", "lift", 1, .00005001),
        ):
            expected = read_export(num).rename(columns={"product_a": "item_a", "product_b": "item_b", ref_col: col})
            observed = product.assign(**{col: product[col] * factor})
            cols = [*pair_keys, "pair_count", col]
            compare(f"Product pairs · export {num}", sorted_by(observed[cols], pair_keys), sorted_by(expected[cols], pair_keys),
                    atol=tolerance)
        forward = product.assign(confidence_pct=product.confidence_ab * 100)
        reverse = product.assign(item_a=product.item_b, item_b=product.item_a, confidence_pct=product.confidence_ba * 100)
        cols = [*pair_keys, "pair_count", "confidence_pct"]
        exp34 = read_export(34).rename(columns={"product_a": "item_a", "product_b": "item_b"})
        compare("Both directional confidence values · export 34",
                sorted_by(pd.concat([forward[cols], reverse[cols]]), pair_keys), sorted_by(exp34[cols], pair_keys), atol=.00005001)
        exp41 = read_export(41).rename(columns={"category_a": "item_a", "category_b": "item_b"})
        for col, ref_col, factor, tolerance in (
            ("support", "support_pct", 100, .00050001), ("confidence_ab", "confidence_a_to_b_pct", 100, .00500001),
            ("confidence_ba", "confidence_b_to_a_pct", 100, .00500001), ("lift", "lift", 1, .00050001),
        ):
            cols = [*pair_keys, "pair_count", col]
            compare(f"Category {col} · export 41", sorted_by(category.assign(**{col: category[col]*factor})[cols], pair_keys),
                    sorted_by(exp41.rename(columns={ref_col: col})[cols], pair_keys), atol=tolerance)
    compare("Shortlisted product pairs", len(cross_selling_candidates(product)), 5)
    compare("Product pairs passing the persistence screen", len(pilot_candidates(product)), 3)
    category_pilot = recommendation_directions(pilot_candidates(category))
    for label, sql_pairs, displayed in (
        ("products", sql["product_associations"], data.product_pairs),
        ("categories", sql["category_associations"], data.category_pairs),
    ):
        unique = ["item_a", "item_b"]
        expected_rank = sql_pairs.sort_values(["pair_count", "lift", *unique], ascending=[False, False, True, True])
        compare(f"{label} ranking by count, lift and canonical IDs · SQL",
                displayed[unique].reset_index(drop=True), expected_rank[unique].reset_index(drop=True))
        for count, lift in ((1, 0), (2, 0), (10, 1.2), (100, 9000)):
            expected = sql_pairs.query("pair_count >= @count and lift >= @lift")
            observed = filter_pairs(displayed, count, lift)
            compare(f"{label} filter {count=} {lift=}", sorted_by(observed[unique], unique), sorted_by(expected[unique], unique))
        screen = sql_pairs.query("pair_count >= 10 and orders_a >= 50 and orders_b >= 50 and lift > 1")
        recurring = screen.query("shared_2017 >= 2 and shared_2018 >= 2")
        compare(f"{label} candidate screen · SQL", sorted_by(cross_selling_candidates(displayed)[unique], unique),
                sorted_by(screen[unique], unique))
        compare(f"{label} recurrence screen · SQL", sorted_by(pilot_candidates(displayed)[unique], unique),
                sorted_by(recurring[unique], unique))
    if has_history:
        compare("Shared category orders for cross-sell · export 44", int(category_pilot.pair_count.iloc[0]) if len(category_pilot) else 0,
                int(read_export(44).pair_count.iloc[0]))
    cols = ["order_id", "timing", "review_score", "review_phase"]
    reference_reviews = sql["reviews"].astype({"review_score": "Int64"})
    compare("Per-order delivery timing and latest review · SQL", sorted_by(data.experience[cols], "order_id"),
            reference_reviews)

    compare("Timing group rates, coverage and duration · SQL", sorted_by(delivery_summary(data.experience), "timing"),
            sql["timing_summary"], atol=1e-12)
    compare("Review phases, denominators and coverage · SQL", delivery_review_phases(data.experience),
            sql["delivery_review_phases"].astype({"low_share": "Float64"}), atol=1e-12)
    customers = load_customer_data()
    grid = customers.retention.assign(
        cohort_month=customers.retention["cohort_month"].dt.strftime("%Y-%m-%d"),
        observed=customers.retention["observed"].astype(int),
    )
    compare("Customer retention grid including censoring · SQL", grid, sql["customer_cohorts"], atol=1e-12)
    compare("Monthly new, active and returning buyers · SQL",
            customers.monthly.assign(month=customers.monthly["month"].dt.strftime("%Y-%m-%d")),
            sql["customer_monthly"])
    order_value = customers.order_value.set_index("purchase_type")
    customer_counts = {
        "unique_buyers": customers.buyers, "repeat_buyers": customers.repeat_buyers,
        "first_orders": int(order_value.at["First purchase", "orders"]),
        "repeat_orders": int(order_value.at["Repeat purchase", "orders"]),
        "first_merchandise_cents": int(order_value.at["First purchase", "merchandise_cents"]),
        "repeat_merchandise_cents": int(order_value.at["Repeat purchase", "merchandise_cents"]),
    }
    for metric, expected in sql["customer_window"].itertuples(index=False, name=None):
        compare(f"{metric} · SQL", customer_counts[metric], int(expected))
    rule_cols = sql["temporal_rule_counts"].columns.tolist()
    rules = data.temporal_rules.reindex(columns=rule_cols).copy()
    rules["replicated"] = rules["replicated"].astype(int)
    compare("Discovery selection and out-of-time rule metrics · SQL", sorted_by(rules, ["level", "source_id", "target_id"]),
            sql["temporal_rule_counts"], atol=1e-12)
    quality_profile = {key: int(value) for key, value in sql["quality_profile"].itertuples(index=False, name=None)}
    for key, count in quality_profile.items():
        if key in data.quality:
            compare(f"{key} · SQL", data.quality[key], count)
    for key in ("payment_rows_missing_order", "item_rows_missing_seller", "orders_missing_customer"):
        compare(key, quality_profile[key], 0)
    compare("Corrected historical distinct-order pair maximum",
            int(sql["historical_pair_frequency_corrected"]["shared_orders"].max()), 34)
    legacy_month = sql["historical_monthly_growth_corrected"].set_index("month")
    compare("Corrected historical December 2016 comparison base", int(legacy_month.loc["2016-12-01", "previous_orders"]), 0)
    compare("Exact category Lift threshold counts", sql["category_thresholds"]["pairs_above_one"].tolist(), [4, 1, 1, 1])
    return {
        "period": {"start_inclusive": str(START.date()), "end_exclusive": str(END.date())},
        "checks": checks,
        "quality": data.quality | quality_profile | {k: int(v) for k, v in integrity.items()},
        "observed": {
            "customer_window": customer_counts,
            "temporal_rules": json.loads(data.temporal_rules.to_json(orient="records")),
            "order_count": int(status.orders.sum()), "delivered_count": data.delivered_count,
            "merchandise_value_cents": int(data.sales.value_cents.sum()), "item_lines": int(data.baskets.units.sum()),
            "multi_product_baskets": int(data.baskets.unique_products.gt(1).sum()),
            "single_observation_pairs": int(data.product_pairs.pair_count.eq(1).sum()),
            "product_candidates": pilot_candidates(product).pair.tolist(),
            "delivery_review_breakdown": json.loads(delivery_summary(data.experience).to_json(orient="records")),
            "delivery_review_phases": json.loads(delivery_review_phases(data.experience).to_json(orient="records")),
        },
        "historical_exports": {
            "32": "Legacy result counts all-period joined item rows. Maximum is 100 there and 34 distinct delivered orders in scope.",
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Write JSON to a new report path")
    parser.add_argument("--database", type=Path, default=ROOT / "database" / "smart_basket.db",
                        help="Existing SQLite database to open read-only")
    parser.add_argument("--historical-dir", type=Path, default=ROOT / "results",
                        help="Optional local historical CSV archive")
    args = parser.parse_args()
    try:
        if args.output:
            checked_output(args.output, protected=(RAW,))
        result = validate(args.database, args.historical_dir)
        body = json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
        if args.output:
            with new_file(args.output, protected=(RAW,)) as staged:
                staged.write_text(body, encoding="utf-8")
        else:
            print(body, end="")
    except (OSError, ValueError, sqlite3.Error, csv.Error) as error:
        parser.exit(2, f"{error}\n")
    failed = [row for row in result["checks"] if row["status"] == "fail"]
    passed = sum(row["status"] == "pass" for row in result["checks"])
    skipped = sum(row["status"] == "skip" for row in result["checks"])
    print(f"{passed} passed, {len(failed)} failed, {skipped} skipped", file=sys.stderr)
    raise SystemExit(bool(failed))


if __name__ == "__main__":
    main()
