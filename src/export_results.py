"""Generate traced current and corrected historical CSV exports from SQLite."""

import argparse
from contextlib import closing
import csv
import hashlib
import json
from pathlib import Path
import sqlite3

from dashboard.basket_data import RAW, ROOT
from src.queries import load_queries, open_readonly, parameters
from src.safe_paths import new_directory


EXPORTS = (
    "growth", "status", "monthly_sales", "category_sales", "product_sales",
    "basket_bins", "product_associations", "category_associations", "category_thresholds",
    "timing_summary", "delivery_review_phases", "customer_cohorts", "customer_window", "customer_monthly",
    "temporal_rule_counts", "quality_profile", "historical_monthly_growth_corrected",
    "historical_pair_frequency_corrected",
)


def export_results(database, destination):
    """Write SQL result sets and a manifest into a new directory."""
    queries = load_queries()
    params = parameters()
    records = []
    with new_directory(destination, protected=(RAW,)) as staged:
        with closing(open_readonly(database)) as db:
            db.execute("BEGIN")
            for name in EXPORTS:
                query = queries[name]
                target = staged / f"{name}.csv"
                result = db.execute(query.sql, params)
                # Keep identical outputs across SQLite plans and rebuilt indexes.
                columns = [col[0] for col in result.description]
                rows = sorted(result.fetchall(), key=lambda row: tuple("" if x is None else str(x) for x in row))
                with target.open("x", encoding="utf-8", newline="") as file:
                    writer = csv.writer(file, lineterminator="\n")
                    writer.writerow(columns)
                    writer.writerows(rows)
                records.append({
                    "file": target.name, "query": name, "sql": query.file.relative_to(ROOT).as_posix(),
                    "sql_sha256": hashlib.sha256(query.sql.encode()).hexdigest(),
                    "csv_sha256": hashlib.sha256(target.read_bytes()).hexdigest(), "rows": len(rows),
                    "scope": "corrected historical full snapshot" if name.startswith("historical_") else "current analysis",
                })
        manifest = {"parameters": params, "sqlite_version": sqlite3.sqlite_version, "exports": records}
        with (staged / "manifest.json").open("x", encoding="utf-8") as file:
            json.dump(manifest, file, indent=2)
            file.write("\n")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = export_results(args.database, args.output_dir)
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.exit(1, f"{error}\n")
    print(f"{len(result['exports'])} CSV exports and manifest written.")


if __name__ == "__main__":
    main()
