"""Validation rules for the sales CSVs. Does not depend on GCP."""
import csv
import io
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

COLUMNS = [
    "transaction_id", "store_id", "sale_ts", "product_id", "product_name",
    "category", "quantity", "unit_price", "payment_method",
]
FILE_NAME = re.compile(r"sales_(S\d{3})_(\d{4}-\d{2}-\d{2})\.csv")
MAX_ERRORS = 50


def parse_name(name):
    """Returns (store_id, date), or None if the name does not follow the format."""
    match = FILE_NAME.fullmatch(name)
    if not match:
        return None
    try:
        return match[1], date.fromisoformat(match[2])
    except ValueError:
        return None


def validate(name, content):
    """Returns (rows, errors). A single error rejects the whole file."""
    parsed = parse_name(name)
    if parsed is None:
        return [], ["file name does not follow sales_<store_id>_<YYYY-MM-DD>.csv"]
    store_id, sale_date = parsed

    try:
        text = content.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text, newline=""), strict=True)
        header = reader.fieldnames or []
        if sorted(header) != sorted(COLUMNS):
            missing = [c for c in COLUMNS if c not in header]
            return [], [f"wrong columns; missing: {missing}; received: {header}"]
        rows = list(reader)
    except UnicodeDecodeError:
        return [], ["file is not UTF-8"]
    except csv.Error as exc:
        return [], [f"malformed CSV: {exc}"]

    if not rows:
        return [], ["file has no rows"]

    errors = []
    seen = set()
    for number, row in enumerate(rows, start=1):
        errors += [f"row {number}: {e}" for e in row_errors(row, store_id, sale_date, seen)]
        if len(errors) >= MAX_ERRORS:
            errors = errors[:MAX_ERRORS] + ["more errors not listed"]
            break
    return ([], errors) if errors else (rows, [])


def row_errors(row, store_id, sale_date, seen):
    if None in row or None in row.values():
        return ["wrong number of columns"]

    errors = [f"{c} is empty" for c in COLUMNS if not row[c].strip()]

    if row["transaction_id"] in seen:
        errors.append("repeated transaction_id")
    seen.add(row["transaction_id"])

    if row["store_id"] != store_id:
        errors.append("store_id does not match the file name")

    try:
        if datetime.fromisoformat(row["sale_ts"]).date() != sale_date:
            errors.append("sale_ts does not match the file date")
    except ValueError:
        errors.append("invalid sale_ts")

    if not re.fullmatch(r"[0-9]{1,9}", row["quantity"]) or int(row["quantity"]) == 0:
        errors.append("quantity must be an integer greater than 0")

    try:
        price = Decimal(row["unit_price"])
        if not price.is_finite() or price <= 0:
            errors.append("unit_price must be greater than 0")
    except InvalidOperation:
        errors.append("unit_price is not a number")
    return errors
