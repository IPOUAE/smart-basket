"""Order-independent row fingerprints for an exact-grain source reconciliation."""

from hashlib import sha256
import json

from src.contracts import csv_rows, fields, normalize_row

MODULUS = 1 << 256


def fingerprint(rows, columns):
    """Preserve multiplicity while allowing indexes to change scan order."""
    floating = {i for i, (_, spec) in enumerate(columns) if spec[0] == "R"}
    count, accumulator = 0, 0
    for row in rows:
        normalized = [round(value, 12) if i in floating and value is not None else value
                      for i, value in enumerate(row)] if floating else row
        payload = json.dumps(normalized, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")
        accumulator += int.from_bytes(sha256(payload).digest())
        count += 1
    return count, f"{accumulator % MODULUS:064x}"


def compare_table(database, table, source):
    columns = fields(table)
    expected_names = [name for name, _ in columns]
    actual_names = [row[1] for row in database.execute(f"PRAGMA table_info({table})")]
    if actual_names != expected_names:
        return actual_names, expected_names, None, None
    selection = ", ".join(expected_names)
    expected = fingerprint(csv_rows(source, columns), columns)
    actual = fingerprint((normalize_row(row, columns)
                          for row in database.execute(f"SELECT {selection} FROM {table}")), columns)
    return actual_names, expected_names, actual, expected
