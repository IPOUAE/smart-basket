"""Rebuild the Olist SQLite database at a new path."""
import argparse
import sqlite3
from contextlib import closing
import csv
from pathlib import Path

from dashboard.basket_data import RAW, source_versions
from src.contracts import csv_rows, fields, source_paths, sqlite_schema
from src.safe_paths import new_file


def build_database(destination):
    sources = source_paths(RAW)
    initial_sources = source_versions(sources.values())
    with new_file(destination, protected=(RAW,)) as staged:
        with closing(sqlite3.connect(staged)) as db:
            db.execute("PRAGMA foreign_keys = ON")
            with db:
                for table, source in sources.items():
                    db.execute(sqlite_schema(table))
                    columns = fields(table)
                    money = {i for i, (_, spec) in enumerate(columns) if spec.startswith("M")}
                    values = (
                        tuple(value / 100 if i in money else value for i, value in enumerate(row))
                        for row in csv_rows(source, columns)
                    )
                    slots = ", ".join("?" for _ in columns)
                    db.executemany(f"INSERT INTO {table} VALUES ({slots})", values)
                for table, column in (
                    ("orders", "order_purchase_timestamp"), ("order_items", "product_id"),
                    ("order_items", "seller_id"), ("orders", "customer_id"), ("geolocation", "geolocation_zip_code_prefix"),
                ):
                    db.execute(f"CREATE INDEX ix_{table}_{column} ON {table} ({column})")
            if db.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                raise ValueError("Rebuilt SQLite database failed quick_check.")
        if source_versions(sources.values()) != initial_sources:
            raise ValueError("A source CSV changed during the rebuild.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path, help="Path to a new SQLite file")
    args = parser.parse_args()
    try:
        build_database(args.output)
    except (OSError, ValueError, sqlite3.Error, csv.Error) as error:
        parser.exit(1, f"{error}\n")
    print(f"SQLite database created at {args.output.resolve()}")


if __name__ == "__main__":
    main()
