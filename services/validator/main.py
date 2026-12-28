"""Servicio de Cloud Run: recibe el aviso de un archivo nuevo, lo valida y lo carga en BigQuery.

Pub/Sub puede entregar el mismo aviso más de una vez. Para no duplicar datos, el ID del job de
carga se arma con el archivo y su versión: BigQuery no acepta dos jobs con el mismo ID.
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

    # Se responde 204 para que Pub/Sub no reintente algo que nunca va a servir.
    if (
        attributes.get("eventType") != "OBJECT_FINALIZE"
        or attributes.get("bucketId") != LANDING
        or not name or name.endswith("/") or not generation.isdigit()
    ):
        log("WARNING", "aviso ignorado", attributes=attributes)
        return "", 204

    # Una excepción devuelve 500 y Pub/Sub reintenta.
    process(name, int(generation))
    return "", 204


def process(name, generation):
    blob = gcs.bucket(LANDING).blob(name, generation=generation)
    try:
        content = blob.download_as_bytes()
    except NotFound:
        log("INFO", "el archivo ya se había procesado", file=name, generation=generation)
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
        log("WARNING", "archivo rechazado", file=name, generation=generation, errors=errors)
        return

    load(name, generation, rows)
    move(blob, PROCESSED, target, generation)
    log("INFO", "archivo cargado", file=name, generation=generation, rows=len(rows))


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

    # Si un intento anterior falló, su ID queda usado: se prueba con el siguiente.
    for attempt in range(1, MAX_LOAD_ATTEMPTS + 1):
        job_id = f"store-sales-{key}-{attempt}"
        try:
            job = bq.load_table_from_json(
                records, RAW_TABLE, job_id=job_id, location=LOCATION, job_config=config
            )
        except Conflict:
            job = bq.get_job(job_id, location=LOCATION)
            job.exception()  # espera a que termine
            if job.error_result:
                continue
            return
        job.result()
        return
    raise RuntimeError(f"la carga de {name} falló {MAX_LOAD_ATTEMPTS} veces")


def move(blob, bucket_name, target, generation):
    source = blob.bucket
    try:
        source.copy_blob(blob, gcs.bucket(bucket_name), target, source_generation=generation)
        source.delete_blob(blob.name, if_generation_match=generation)
    except (NotFound, PreconditionFailed):
        # Otra entrega del mismo aviso ya lo movió, o se subió una versión nueva del archivo.
        log("INFO", "el original ya no estaba", file=blob.name, generation=generation)
