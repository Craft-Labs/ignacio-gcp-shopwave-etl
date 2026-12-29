"""Cloud Run service: gets the notification of a new file, validates it and loads it into BigQuery.

Pub/Sub may deliver the same notification more than once. To avoid duplicates, the load job ID is
built from the file and its version: BigQuery does not accept two jobs with the same ID.
"""
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import PurePosixPath

from flask import Flask, request
from google.api_core.exceptions import Conflict, NotFound, PreconditionFailed
from google.cloud import bigquery, storage

from validation import COLUMNS, parse_name, validate

app = Flask(__name__)

LANDING = os.environ["LANDING_BUCKET"]
PROCESSED = os.environ["PROCESSED_BUCKET"]
REJECTED = os.environ["REJECTED_BUCKET"]
RAW_TABLE = os.environ["RAW_TABLE"]
LOCATION = os.environ.get("BQ_LOCATION", "us-central1")
MAX_LOAD_ATTEMPTS = 5

SCHEMA = [bigquery.SchemaField(c, "STRING") for c in COLUMNS] + [
    bigquery.SchemaField("sale_date", "DATE", "REQUIRED"),
    bigquery.SchemaField("source_file", "STRING", "REQUIRED"),
    bigquery.SchemaField("source_generation", "INT64", "REQUIRED"),
    bigquery.SchemaField("ingested_at", "TIMESTAMP", "REQUIRED"),
]

gcs = storage.Client()
bq = bigquery.Client()


def log(severity, message, **fields):
    print(json.dumps({"severity": severity, "message": message, **fields}, ensure_ascii=False), flush=True)


@app.post("/")
def receive():
    envelope = request.get_json(silent=True)
    message = envelope.get("message") if isinstance(envelope, dict) else None
    attributes = message.get("attributes") if isinstance(message, dict) else None
    attributes = attributes if isinstance(attributes, dict) else {}
    name = attributes.get("objectId", "")
    generation = attributes.get("objectGeneration", "")

    # Return 204 so Pub/Sub does not retry something that will never work.
    if (
        attributes.get("eventType") != "OBJECT_FINALIZE"
        or attributes.get("bucketId") != LANDING
        or not name or name.endswith("/") or not generation.isdigit()
    ):
        log("WARNING", "notification ignored", attributes=attributes)
        return "", 204

    # An exception returns 500 and Pub/Sub retries.
    process(name, int(generation))
    return "", 204


def process(name, generation):
    blob = gcs.bucket(LANDING).blob(name, generation=generation)
    try:
        content = blob.download_as_bytes()
    except NotFound:
        log("INFO", "file was already processed", file=name, generation=generation)
        return

    rows, errors = validate(name, content)
    path = PurePosixPath(name)
    target = str(path.with_name(f"{path.stem}_{generation}{path.suffix}"))

    if errors:
        report = json.dumps({"file": name, "errors": errors}, ensure_ascii=False, indent=2)
        gcs.bucket(REJECTED).blob(f"{target}.errors.json").upload_from_string(
            report, content_type="application/json; charset=utf-8"
        )
        move(blob, REJECTED, target, generation)
        log("WARNING", "file rejected", file=name, generation=generation, errors=errors)
        return

    load(name, generation, rows)
    move(blob, PROCESSED, target, generation)
    log("INFO", "file loaded", file=name, generation=generation, rows=len(rows))


def load(name, generation, rows):
    _, sale_date = parse_name(name)
    extra = {
        "sale_date": sale_date.isoformat(),
        "source_file": name,
        "source_generation": generation,
        "ingested_at": datetime.now(timezone.utc).isoformat(),
    }
    records = [{**row, **extra} for row in rows]
    config = bigquery.LoadJobConfig(
        schema=SCHEMA,
        write_disposition="WRITE_APPEND",
        create_disposition="CREATE_NEVER",
    )
    key = hashlib.sha256(f"{LANDING}/{name}#{generation}".encode()).hexdigest()[:32]

    # If a previous attempt failed, its ID is already taken: try the next one.
    for attempt in range(1, MAX_LOAD_ATTEMPTS + 1):
        job_id = f"store-sales-{key}-{attempt}"
        try:
            job = bq.load_table_from_json(
                records, RAW_TABLE, job_id=job_id, location=LOCATION, job_config=config
            )
        except Conflict:
            job = bq.get_job(job_id, location=LOCATION)
            job.exception()  # waits for it to finish
            if job.error_result:
                continue
            return
        job.result()
        return
    raise RuntimeError(f"loading {name} failed {MAX_LOAD_ATTEMPTS} times")


def move(blob, bucket_name, target, generation):
    source = blob.bucket
    try:
        source.copy_blob(blob, gcs.bucket(bucket_name), target, source_generation=generation)
        source.delete_blob(blob.name, if_generation_match=generation)
    except (NotFound, PreconditionFailed):
        # Another delivery already moved it, or a new version of the file was uploaded.
        log("INFO", "source file was already gone", file=blob.name, generation=generation)
