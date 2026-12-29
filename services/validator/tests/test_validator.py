import csv
import os
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from google.api_core.exceptions import Conflict, NotFound

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "services" / "validator"))
os.environ.update(LANDING_BUCKET="landing", PROCESSED_BUCKET="processed",
                  REJECTED_BUCKET="rejected", RAW_TABLE="p.raw.store_sales")
with patch("google.cloud.storage.Client"), patch("google.cloud.bigquery.Client"):
    import main
from validation import validate

SAMPLES = ROOT / "sample_data"
with (SAMPLES / "manifest.csv").open(encoding="utf-8") as f:
    MANIFEST = list(csv.DictReader(f))
GOOD = next(SAMPLES.glob("good/*.csv"))


@pytest.mark.parametrize("item", MANIFEST, ids=lambda i: i["file"])
def test_samples_match_manifest(item):
    path = SAMPLES / item["file"]
    rows, errors = validate(path.name, path.read_bytes())
    if item["expected"] == "accepted":
        assert not errors and len(rows) == int(item["rows"])
    else:
        assert errors and not rows


@pytest.mark.parametrize("name", ["sales.csv", "sales_S001_2026-13-01.csv", "x/sales_S001_2026-12-27.csv"])
def test_bad_name(name):
    assert validate(name, GOOD.read_bytes())[1]


@pytest.mark.parametrize("content", [b"", b"\xff\xfe\x00", GOOD.read_bytes() + b"only,three,fields\n"])
def test_bad_content(content):
    assert validate(GOOD.name, content)[1]


@pytest.fixture
def cloud():
    main.gcs, main.bq = MagicMock(), MagicMock()
    buckets = {}
    main.gcs.bucket.side_effect = lambda n: buckets.setdefault(n, MagicMock(name=n))
    blob = buckets.setdefault("landing", MagicMock()).blob.return_value
    blob.bucket = buckets["landing"]
    return blob, buckets


def send(name, **changes):
    attributes = {"eventType": "OBJECT_FINALIZE", "bucketId": "landing",
                  "objectId": name, "objectGeneration": "7", **changes}
    return main.app.test_client().post("/", json={"message": {"attributes": attributes}})


def test_valid_file_is_loaded_and_moved(cloud):
    blob, buckets = cloud
    blob.download_as_bytes.return_value = GOOD.read_bytes()
    assert send(GOOD.name).status_code == 204
    records = main.bq.load_table_from_json.call_args.args[0]
    assert len(records) == 200 and records[0]["source_generation"] == 7
    copy = buckets["landing"].copy_blob.call_args
    assert copy.args[1] is buckets["processed"] and copy.args[2] == f"{GOOD.stem}_7.csv"
    buckets["landing"].delete_blob.assert_called_once()


def test_invalid_file_never_reaches_bigquery(cloud):
    blob, buckets = cloud
    blob.download_as_bytes.return_value = b"a,b\n1,2\n"
    assert send(GOOD.name).status_code == 204
    main.bq.load_table_from_json.assert_not_called()
    assert buckets["landing"].copy_blob.call_args.args[1] is buckets["rejected"]


def test_repeated_notice_does_not_load_twice(cloud):
    blob, _ = cloud
    blob.download_as_bytes.return_value = GOOD.read_bytes()
    main.bq.load_table_from_json.side_effect = Conflict("already exists")
    main.bq.get_job.return_value.error_result = None
    assert send(GOOD.name).status_code == 204
    assert main.bq.load_table_from_json.call_count == 1


def test_failed_load_is_retried_with_new_id(cloud):
    blob, _ = cloud
    blob.download_as_bytes.return_value = GOOD.read_bytes()
    main.bq.load_table_from_json.side_effect = [Conflict("already exists"), MagicMock()]
    main.bq.get_job.return_value.error_result = {"reason": "backendError"}
    assert send(GOOD.name).status_code == 204
    ids = [c.kwargs["job_id"] for c in main.bq.load_table_from_json.call_args_list]
    assert ids[0].endswith("-1") and ids[1].endswith("-2")


def test_load_error_keeps_file_and_asks_for_retry(cloud):
    blob, buckets = cloud
    blob.download_as_bytes.return_value = GOOD.read_bytes()
    main.bq.load_table_from_json.return_value.result.side_effect = RuntimeError("failure")
    assert send(GOOD.name).status_code == 500
    buckets["landing"].delete_blob.assert_not_called()


def test_already_processed_and_ignored_notices(cloud):
    blob, _ = cloud
    blob.download_as_bytes.side_effect = NotFound("not found")
    assert send(GOOD.name).status_code == 204
    assert send("folder/").status_code == 204
    assert send(GOOD.name, bucketId="other").status_code == 204
    assert main.app.test_client().post("/", data="garbage").status_code == 204
    main.bq.load_table_from_json.assert_not_called()
