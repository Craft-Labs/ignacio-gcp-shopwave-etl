"""Cloud Run job: publishes simulated online orders to Pub/Sub, including some invalid ones."""
import json
import os
import random
import time
import uuid
from datetime import datetime, timezone

PRODUCTS = [
    ("P001", "Basic T-shirt", "Apparel", 15.00),
    ("P002", "Straight jeans", "Apparel", 48.00),
    ("P003", "Urban sneakers", "Footwear", 82.50),
    ("P004", "Leather boots", "Footwear", 120.00),
    ("P005", "Bluetooth headphones", "Electronics", 39.90),
    ("P006", "USB-C charger", "Electronics", 18.75),
    ("P007", "Table lamp", "Home", 27.30),
    ("P008", "Towel set", "Home", 22.00),
]


def make_order(rng, failed_rate):
    product_id, name, category, price = rng.choice(PRODUCTS)
    return {
        "order_id": f"W-{uuid.uuid4()}",
        "order_ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "customer_id": f"C{rng.randint(1, 500):04d}",
        "product_id": product_id,
        "product_name": name,
        "category": category,
        "quantity": rng.randint(1, 4),
        "unit_price": price,
        "payment_method": rng.choice(["credit", "debit", "wallet"]),
        "status": "failed" if rng.random() < failed_rate else "completed",
    }


def make_invalid(rng, failed_rate):
    order = make_order(rng, failed_rate)
    problem = rng.choice(["missing_field", "negative_quantity", "broken_json"])
    if problem == "missing_field":
        del order["product_id"]
    elif problem == "negative_quantity":
        order["quantity"] = -1
    payload = json.dumps(order)
    return payload[:-10] if problem == "broken_json" else payload


def main():
    from google.cloud import pubsub_v1

    topic = os.environ["TOPIC"]
    valid = int(os.environ.get("VALID_ORDERS", "57"))
    invalid = int(os.environ.get("INVALID_ORDERS", "3"))
    seconds = float(os.environ.get("DURATION_SECONDS", "30"))
    failed_rate = float(os.environ.get("FAILED_RATE", "0.05"))

    rng = random.Random()
    kinds = [True] * valid + [False] * invalid
    rng.shuffle(kinds)
    publisher = pubsub_v1.PublisherClient()
    futures = []
    for is_valid in kinds:
        payload = json.dumps(make_order(rng, failed_rate)) if is_valid else make_invalid(rng, failed_rate)
        futures.append(publisher.publish(topic, payload.encode()))
        time.sleep(seconds / len(kinds))
    for future in futures:
        future.result(timeout=60)
    print(json.dumps({"severity": "INFO", "message": "orders published", "valid": valid, "invalid": invalid}))


if __name__ == "__main__":
    main()
