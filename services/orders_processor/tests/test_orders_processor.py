import base64
import json
import os
import random
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

SERVICES = Path(__file__).resolve().parents[2]
sys.path += [str(SERVICES / "orders_processor"), str(SERVICES / "simulator")]
os.environ["RAW_TABLE"] = "p.raw.online_orders"
with patch("google.cloud.bigquery.Client"):
    import app as processor
from simulate_orders import make_invalid, make_order


@pytest.fixture(autouse=True)
def bq():
    processor.bq = MagicMock()
    processor.bq.insert_rows_json.return_value = []
    return processor.bq


def send(payload):
    message = {"messageId": "1", "publishTime": "2026-12-29T16:00:00Z",
               "data": base64.b64encode(payload.encode()).decode()}
    return processor.app.test_client().post("/", json={"message": message}).status_code


def test_simulated_valid_orders_are_written(bq):
    rng = random.Random(1)
    for _ in range(50):
        assert send(json.dumps(make_order(rng, 0.5))) == 204
    assert bq.insert_rows_json.call_count == 50
    row = bq.insert_rows_json.call_args.args[1][0]
    assert row["message_id"] == "1" and isinstance(row["quantity"], str)


def test_simulated_invalid_orders_are_rejected(bq):
    rng = random.Random(1)
    for _ in range(50):
        assert send(make_invalid(rng, 0.5)) == 400
    bq.insert_rows_json.assert_not_called()


@pytest.mark.parametrize("change", [
    {"quantity": True}, {"quantity": 1.5}, {"unit_price": 0}, {"unit_price": float("nan")},
    {"unit_price": "15"}, {"status": "other"}, {"order_id": " "}, {"order_ts": "yesterday"},
    {"order_ts": "2026-12-29T10:00:00"}, {"extra": 1},
])
def test_bad_values(bq, change):
    assert send(json.dumps({**make_order(random.Random(1), 0), **change})) == 400
    bq.insert_rows_json.assert_not_called()


def test_other_bad_messages(bq):
    assert send("[]") == 400
    assert processor.app.test_client().post("/", data="garbage").status_code == 400


def test_bigquery_error_asks_for_retry(bq):
    bq.insert_rows_json.return_value = [{"index": 0, "errors": ["x"]}]
    assert send(json.dumps(make_order(random.Random(1), 0))) == 500
