"""Explicit contracts for the nine Olist CSVs and their SQLite mirror."""

import csv
from datetime import datetime
from decimal import Decimal, InvalidOperation
from math import isfinite

# T = text; I = integer; Z = five-digit postal prefix; D = ISO timestamp;
# R = finite float; M = exact nonnegative BRL cents, stored in BRL in the mirror.
SCHEMAS = {
    "customers": "customer_id:T customer_unique_id:T customer_zip_code_prefix:Z customer_city:T customer_state:T",
    "sellers": "seller_id:T seller_zip_code_prefix:Z seller_city:T seller_state:T",
    "products": (
        "product_id:T product_category_name:T? product_name_lenght:I? product_description_lenght:I? "
        "product_photos_qty:I? product_weight_g:I? product_length_cm:I? product_height_cm:I? product_width_cm:I?"
    ),
    "product_category_name_translation": "product_category_name:T product_category_name_english:T",
    "orders": (
        "order_id:T customer_id:T order_status:T order_purchase_timestamp:D order_approved_at:D? "
        "order_delivered_carrier_date:D? order_delivered_customer_date:D? order_estimated_delivery_date:D"
    ),
    "order_items": "order_id:T order_item_id:I product_id:T seller_id:T shipping_limit_date:D price:M freight_value:M",
    "order_payments": "order_id:T payment_sequential:I payment_type:T payment_installments:I payment_value:M",
    "order_reviews": (
        "review_id:T order_id:T review_score:I review_comment_title:T? review_comment_message:T? "
        "review_creation_date:D review_answer_timestamp:D"
    ),
    "geolocation": "geolocation_zip_code_prefix:Z geolocation_lat:R geolocation_lng:R geolocation_city:T geolocation_state:T",
}

KEYS = {
    "customers": ("customer_id",), "sellers": ("seller_id",), "products": ("product_id",),
    "product_category_name_translation": ("product_category_name",), "orders": ("order_id",),
    "order_items": ("order_id", "order_item_id"), "order_payments": ("order_id", "payment_sequential"),
    "order_reviews": ("order_id", "review_id", "review_answer_timestamp"),
}
REFERENCES = {
    "orders": {"customer_id": "customers"},
    "order_items": {"order_id": "orders", "product_id": "products", "seller_id": "sellers"},
    "order_payments": {"order_id": "orders"},
    "order_reviews": {"order_id": "orders"},
}
STATUSES = ("approved", "canceled", "created", "delivered", "invoiced", "processing", "shipped", "unavailable")
COLUMN_CHECKS = {
    "order_status": "order_status IN (" + ", ".join(repr(x) for x in STATUSES) + ")",
    "review_score": "review_score BETWEEN 1 AND 5",
    "order_item_id": "order_item_id >= 1",
    "payment_sequential": "payment_sequential >= 1",
    "geolocation_lat": "geolocation_lat BETWEEN -90 AND 90",
    "geolocation_lng": "geolocation_lng BETWEEN -180 AND 180",
}


def fields(table):
    return [tuple(column.split(":")) for column in SCHEMAS[table].split()]


def source_paths(raw):
    paths = {table: raw / ("olist_" + table + "_dataset.csv") for table in SCHEMAS}
    table = "product_category_name_translation"
    paths[table] = raw / f"{table}.csv"
    missing = [path.name for path in paths.values() if not path.is_file()]
    extra = {p.name for p in raw.glob("*.csv")} - {p.name for p in paths.values()}
    if missing or extra:
        raise ValueError(f"Unexpected Olist sources. Missing: {sorted(missing)}. Extra: {sorted(extra)}.")
    return paths


def normalize(value, spec):
    if value is None or value == "":
        if spec.endswith("?"):
            return None
        raise ValueError("required value is missing")
    kind = spec[0]
    if kind == "D":
        dt = datetime.fromisoformat(value)
        if dt.isoformat(sep=" ", timespec="seconds") != value:
            raise ValueError("expected YYYY-MM-DD HH:MM:SS")
    elif kind == "I" or kind == "M":
        if isinstance(value, int) and value >= 0 and kind == "I":
            return value
        number = Decimal(str(value)) * (100 if kind == "M" else 1)
        if not number.is_finite() or number < 0 or number != number.to_integral_value():
            raise ValueError("expected a nonnegative integer or exact nonnegative cents")
        return int(number)
    elif kind == "R":
        number = float(value)
        if not isfinite(number):
            raise ValueError("expected a finite number")
        return number
    elif kind == "Z":
        if isinstance(value, int):
            value = f"{value:05d}"  # Legacy SQLite import used integer ZIP prefixes.
        if len(value) != 5 or not value.isascii() or not value.isdecimal():
            raise ValueError("expected a five-digit ZIP prefix")
    return value


def normalize_row(row, columns):
    if len(row) != len(columns):
        raise ValueError(f"expected {len(columns)} fields, found {len(row)}")
    normalized = []
    for value, (name, spec) in zip(row, columns, strict=True):
        try:
            normalized.append(normalize(value, spec))
        except (TypeError, ValueError, InvalidOperation) as error:
            raise ValueError(f"{name}: {error}") from error
    return tuple(normalized)


def csv_rows(path, columns):
    with path.open(encoding="utf-8-sig", newline="") as source:
        rows = csv.reader(source, strict=True)
        if next(rows, None) != [name for name, _ in columns]:
            raise ValueError(f"{path.name}: unexpected CSV header.")
        for row in rows:
            try:
                yield normalize_row(row, columns)
            except ValueError as error:
                raise ValueError(f"{path.name}, physical line {rows.line_num}: {error}") from error


def sqlite_schema(table):
    parts = []
    for name, spec in fields(table):
        kind = spec[0]
        affinity = {"I": "INTEGER", "M": "REAL", "R": "REAL"}.get(kind, "TEXT")
        checks = []
        if kind == "I":
            checks.append(f"{name} >= 0")
        if kind == "M":
            checks.append(f"{name} >= 0 AND abs({name} * 100 - round({name} * 100)) < 0.000001")
        if kind == "Z":
            checks.append(f"{name} GLOB '[0-9][0-9][0-9][0-9][0-9]'")
        if kind == "D":
            checks.append(f"datetime({name}) IS NOT NULL AND datetime({name}) = {name}" if not spec.endswith("?")
                          else f"{name} IS NULL OR (datetime({name}) IS NOT NULL AND datetime({name}) = {name})")
        if name in COLUMN_CHECKS:
            checks.append(COLUMN_CHECKS[name])
        constraints = " NOT NULL" if not spec.endswith("?") else ""
        constraints += "".join(f" CHECK ({rule})" for rule in checks)
        if name in REFERENCES.get(table, {}):
            constraints += f" REFERENCES {REFERENCES[table][name]}({name})"
        parts.append(f"{name} {affinity}{constraints}")
    if table in KEYS:
        parts.append(f"PRIMARY KEY ({', '.join(KEYS[table])})")
    return f"CREATE TABLE {table} ({', '.join(parts)}) STRICT"
