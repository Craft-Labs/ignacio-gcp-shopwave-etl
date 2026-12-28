"""Reglas de validación de los CSV de ventas. No depende de GCP."""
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
    """Devuelve (store_id, fecha) o None si el nombre no respeta el formato."""
    match = FILE_NAME.fullmatch(name)
    if not match:
        return None
    try:
        return match[1], date.fromisoformat(match[2])
    except ValueError:
        return None


def validate(name, content):
    """Devuelve (filas, errores). Con un solo error se rechaza el archivo completo."""
    parsed = parse_name(name)
    if parsed is None:
        return [], ["el nombre no respeta sales_<store_id>_<AAAA-MM-DD>.csv"]
    store_id, sale_date = parsed

    try:
        text = content.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text, newline=""), strict=True)
        header = reader.fieldnames or []
        if sorted(header) != sorted(COLUMNS):
            missing = [c for c in COLUMNS if c not in header]
            return [], [f"columnas incorrectas; faltan: {missing}; recibidas: {header}"]
        rows = list(reader)
    except UnicodeDecodeError:
        return [], ["el archivo no está en UTF-8"]
    except csv.Error as exc:
        return [], [f"CSV mal formado: {exc}"]

    if not rows:
        return [], ["el archivo no tiene filas"]

    errors = []
    seen = set()
    for number, row in enumerate(rows, start=1):
        errors += [f"fila {number}: {e}" for e in row_errors(row, store_id, sale_date, seen)]
        if len(errors) >= MAX_ERRORS:
            errors = errors[:MAX_ERRORS] + ["hay más errores sin listar"]
            break
    return ([], errors) if errors else (rows, [])


def row_errors(row, store_id, sale_date, seen):
    if None in row or None in row.values():
        return ["cantidad de columnas incorrecta"]

    errors = [f"{c} vacío" for c in COLUMNS if not row[c].strip()]

    if row["transaction_id"] in seen:
        errors.append("transaction_id repetido")
    seen.add(row["transaction_id"])

    if row["store_id"] != store_id:
        errors.append("store_id no coincide con el nombre del archivo")

    try:
        if datetime.fromisoformat(row["sale_ts"]).date() != sale_date:
            errors.append("sale_ts no coincide con la fecha del archivo")
    except ValueError:
        errors.append("sale_ts inválido")

    if not re.fullmatch(r"[0-9]{1,9}", row["quantity"]) or int(row["quantity"]) == 0:
        errors.append("quantity debe ser un entero mayor que 0")

    try:
        price = Decimal(row["unit_price"])
        if not price.is_finite() or price <= 0:
            errors.append("unit_price debe ser mayor que 0")
    except InvalidOperation:
        errors.append("unit_price no es un número")
    return errors
