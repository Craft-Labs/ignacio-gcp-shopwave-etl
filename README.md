# ShopWave ETL on GCP

Batch and real-time ETL for ShopWave, a fictional retailer with physical stores and online sales.

## Proposed architecture

```
BATCH (stores)
CSV -> landing bucket -> Pub/Sub (file notification) -> Cloud Run (validates)
         valid file   -> BigQuery raw -> processed bucket
         invalid file -> rejected bucket

STREAMING (online)
Simulator -> Pub/Sub -> Cloud Run (validates) -> BigQuery raw
                          invalid message -> dead-letter topic

DAILY
Composer: raw -> staging -> data quality checks -> curated -> reconciliation
Looker Studio reads from curated only
```

## Conventions

| Item | Value |
|---|---|
| Region | `us-central1` for everything |
| Buckets | `<PROJECT_ID>-landing`, `<PROJECT_ID>-processed`, `<PROJECT_ID>-rejected` |
| Datasets | `raw`, `staging`, `curated` |
| Files | `sales_<store_id>_<YYYY-MM-DD>.csv` |

## CSV validation rules

If any rule fails, the whole file is rejected, so a partial load never reaches the dashboard.

- The name follows the format and matches the `store_id` and date of every row.
- The columns are exactly the expected ones, with no empty fields, and there is at least one row.
- `transaction_id` is not empty or repeated.
- `quantity` is an integer greater than 0 and `unit_price` is a number greater than 0.

## Sample data

```
python sample_data/generate_sales.py --date 2026-12-27
```

Creates files in `sample_data/good/` and `sample_data/bad/`. `manifest.csv` lists how many rows
each file has and whether it should be accepted. It is the baseline for the reconciliation.

## Status

- [ ] 1. Foundation: buckets, datasets, service accounts, budget
- [x] 2. Sample data
- [ ] 3. Batch
- [ ] 4. Streaming and dead-letter
- [ ] 5. Staging, curated and reconciliation
- [ ] 6. Composer DAG
- [ ] 7. Dashboard, evidence and cleanup

The step-by-step log with screenshots is in [docs/project-log.md](docs/project-log.md), and the resources we create are listed in [docs/resources.md](docs/resources.md).
