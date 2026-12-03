"""Build the portfolio demo snapshot from canonical queries on a verified SQLite rebuild."""

import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3

from dashboard.basket_data import RAW
from src.queries import load_queries, open_readonly, parameters
from src.safe_paths import new_file


MIN_CELL = 10
TIMINGS = ("Late", "On time or early")
PHASES = ("Before receipt", "At or after receipt")


def public_count(value):
    return value if value is not None and value >= MIN_CELL else None


def build_snapshot(database):
    queries = load_queries()
    params = parameters()
    with closing(open_readonly(database)) as db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN")

        def rows(name):
            return db.execute(queries[name].sql, params).fetchall()

        demand = {row["month"]: row["orders"] for row in rows("growth")}
        value = {row["month"]: row["value_cents"] for row in rows("monthly_sales")}
        customer = {row["metric"]: row["value"] for row in rows("customer_window")}
        basket = [
            {"size": "5+" if row["size"] == 5 else str(row["size"]), "orders": row["orders"]}
            for row in rows("basket_bins")
            if row["measure"] == "unique_products"
        ]
        cohorts = [
            {
                "month": row["cohort_month"][:7],
                "offset": row["offset"],
                "size": row["cohort_size"],
                "observed": bool(row["observed"]),
                "buyers": public_count(row["buyers"]),
            }
            for row in rows("customer_cohorts")
            if row["cohort_size"] >= MIN_CELL
        ]
        reviews = [
            {
                "timing": row["timing"],
                "phase": row["review_phase"],
                "orders": row["orders"],
                "reviews": row["reviews"],
                "low_scores": row["low_reviews"],
            }
            for row in rows("delivery_review_phases")
            if row["timing"] in TIMINGS
            and row["review_phase"] in PHASES
            and min(row["low_reviews"], row["reviews"] - row["low_reviews"]) >= MIN_CELL
        ]

    if any(row["orders"] < MIN_CELL for row in basket):
        raise ValueError("Combine sparse basket bins before publishing.")
    return {
        "period": {"from": params["start"][:7], "through": max(demand)},
        "monthly": [
            {"month": month, "orders": demand[month], "merchandise_cents": value[month]}
            for month in sorted(demand)
        ],
        "customers": {key: customer[key] for key in ("unique_buyers", "repeat_buyers")},
        "cohorts": sorted(cohorts, key=lambda row: (row["month"], row["offset"])),
        "baskets": sorted(basket, key=lambda row: row["size"]),
        "reviews": sorted(reviews, key=lambda row: (TIMINGS.index(row["timing"]), PHASES.index(row["phase"]))),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        snapshot = build_snapshot(args.database)
        with new_file(args.output, protected=(RAW,)) as staged:
            staged.write_text(json.dumps(snapshot, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    except (OSError, sqlite3.Error, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
