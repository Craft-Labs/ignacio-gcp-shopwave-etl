"""Cloud Run service: gets online orders from Pub/Sub, validates them and writes them to BigQuery.

An invalid order returns 400. Pub/Sub retries it and, after the maximum number of attempts,
moves it to the dead-letter topic.
"""
import base64
import binascii
import json
import math
import os
from datetime import datetime, timezone

from flask import Flask, request
from google.cloud import bigquery

FIELDS = [
    "order_id", "order_ts", "customer_id", "product_id", "product_name",
    "category", "quantity", "unit_price", "payment_method", "status",
]
TEXT_FIELDS = [f for f in FIELDS if f not in ("quantity", "unit_price")]
STATUSES = {"completed", "failed"}
RAW_TABLE = os.environ["RAW_TABLE"]

app = Flask(__name__)
bq = bigquery.Client()


def log(severity, message, **fields):
    print(json.dumps({"severity": severity, "message": message, **fields}, ensure_ascii=False), flush=True)


def order_errors(order):
    if not isinstance(order, dict):
        return ["order is not a JSON object"]
    if set(order) != set(FIELDS):
        return [f"wrong fields; missing: {sorted(set(FIELDS) - set(order))}; "
                f"unexpected: {sorted(set(order) - set(FIELDS))}"]

    errors = [f"{f} must be a non-empty text" for f in TEXT_FIELDS
              if not isinstance(order[f], str) or not order[f].strip()]
    if type(order["quantity"]) is not int or order["quantity"] <= 0:
        errors.append("quantity must be an integer greater than 0")
    price = order["unit_price"]
    if type(price) not in (int, float) or not math.isfinite(price) or price <= 0:
        errors.append("unit_price must be a number greater than 0")
    if errors:
        return errors

    if order["status"] not in STATUSES:
        errors.append("unknown status")
    try:
        if datetime.fromisoformat(order["order_ts"]).tzinfo is None:
            errors.append("order_ts has no time zone")
    except ValueError:
        errors.append("invalid order_ts")
    return errors


@app.post("/")
def receive():
    envelope = request.get_json(silent=True)
    message = envelope.get("message") if isinstance(envelope, dict) else None
    if not isinstance(message, dict) or not message.get("messageId") or not message.get("publishTime"):
        return "not a Pub/Sub message", 400
    message_id = message["messageId"]

    try:
        order = json.loads(base64.b64decode(message.get("data", ""), validate=True))
        errors = order_errors(order)
    except (binascii.Error, UnicodeDecodeError, json.JSONDecodeError):
        errors = ["message is not valid JSON"]
    if errors:
        log("WARNING", "order rejected", message_id=message_id, errors=errors)
        return "invalid order", 400

    row = {f: str(order[f]) for f in FIELDS}
    row["message_id"] = message_id
    row["published_at"] = message["publishTime"]
    row["ingested_at"] = datetime.now(timezone.utc).isoformat()

    # The message ID helps BigQuery discard repeated deliveries, but does not guarantee it.
    failures = bq.insert_rows_json(RAW_TABLE, [row], row_ids=[message_id])
    if failures:
        raise RuntimeError(f"BigQuery rejected message {message_id}: {failures}")
    return "", 204
