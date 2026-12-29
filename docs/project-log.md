# Project log

Record of the work done in GCP, with screenshots. A step is marked as verified only when
there is a screenshot of the resource already created.

## Stage 1: Foundation

### 2026-12-28: Project

- **Project ID:** `shopwave-519121`
- **Status:** created; the buckets below already live in this project

![Project form](evidence/01-foundation/01-project.png)

### 2026-12-28: Bucket `shopwave-519121-landing`

Receives the CSV files from the stores.

- **Status:** created and verified

| Option | Value | Reason |
|---|---|---|
| Location | Region, `us-central1` (Iowa) | Same region as every other service |
| Class | Standard | Files are read and moved right away |
| Public access | Blocked | This is sales data |
| Access control | Uniform | Permissions through IAM only; also required by the organization |
| Data protection | Soft delete, versioning and retention disabled | Sample data can be regenerated |
| Lifecycle | Delete objects after 30 days | Avoids piling up files and cost |

![Name](evidence/01-foundation/02-landing-name.png)
![Region](evidence/01-foundation/06-landing-region.png)
![Storage class](evidence/01-foundation/03-landing-class.png)
![Access control](evidence/01-foundation/04-landing-access.png)
![Data protection](evidence/01-foundation/05-landing-protection.png)
![Lifecycle rule created](evidence/01-foundation/07-landing-lifecycle.png)

### 2026-12-28: Buckets `processed` and `rejected`

`processed` keeps the files already loaded and `rejected` the ones that fail validation.

- **Status:** created and verified, with the same region, class and access control as `landing`

![The three buckets created](evidence/01-foundation/08-buckets-created.png)

### 2026-12-28: BigQuery datasets

| Dataset | Contents |
|---|---|
| `raw` | Data as received |
| `staging` | Clean data, with correct types and no duplicates |
| `curated` | Final tables read by the dashboard |

- **Status:** created and verified in `us-central1`

```sql
SELECT schema_name, location, creation_time
FROM `shopwave-519121.region-us-central1.INFORMATION_SCHEMA.SCHEMATA`
ORDER BY schema_name;
```

![Datasets in the Explorer](evidence/01-foundation/09-datasets-explorer.png)
![Region of each dataset](evidence/01-foundation/10-datasets-region.png)

### 2026-12-28: Budget alert `shopwave-alert`

- **Type:** Alerts only. Spend caps cover just a few services, and Composer is not listed among them.
- **Scope:** project `shopwave`, all services, monthly
- **Amount:** USD 100, with alerts at 25, 50, 75 and 100% of actual spend
- **Credits:** not deducted, so spend covered by the free trial also triggers alerts
- **Status:** configured, screenshot of the created budget pending

![Scope](evidence/01-foundation/11-budget-scope.png)
![Thresholds](evidence/01-foundation/12-budget-thresholds.png)

## Stage 3: Batch

### 2026-12-29: Table `raw.store_sales`

Receives the rows of every valid CSV. Created with [sql/01_raw_store_sales.sql](../sql/01_raw_store_sales.sql).

- **Partitioned** by `sale_date` and **clustered** by `store_id`, so queries that filter by them read less data
- Business fields stay as STRING; types are converted in staging
- **Status:** created and verified

![Table created](evidence/02-batch/01-raw-table-created.png)

### 2026-12-29: Service account `validator-sa`

Identity used by the Cloud Run validator. It only gets the access it needs, and it has no keys.

| Resource | Role | Reason |
|---|---|---|
| Project | BigQuery Job User | Run load jobs |
| Buckets `landing`, `processed`, `rejected` | Storage Object User | Read files and move them between buckets |
| Dataset `raw` | BigQuery Data Editor | Write to `raw.store_sales` |

- **Status:** created; bucket roles verified from Cloud Shell

![Service account](evidence/02-batch/02-sa-details.png)
![Project role](evidence/02-batch/03-sa-project-role.png)
![Role on the landing bucket](evidence/02-batch/04-sa-landing-role.png)
![Role on the raw dataset](evidence/02-batch/05-sa-raw-role.png)
![Bucket roles verified](evidence/02-batch/06-bucket-roles-check.png)

### 2026-12-29: Cloud Run service `validator`

Validates each CSV, loads the valid ones into `raw.store_sales` and moves every file to `processed` or `rejected`.

- **Deployed from source** with Cloud Shell: Cloud Build builds the image and Artifact Registry stores it
- **Private:** it only accepts authenticated calls
- **Up to 3 instances**, to keep cost under control
- The default Compute Engine service account builds the image (Cloud Run Builder role); `validator-sa` runs it
- **Status:** deployed and tested (see below)

```bash
gcloud run deploy validator \
  --source services/validator \
  --region us-central1 \
  --service-account validator-sa@shopwave-519121.iam.gserviceaccount.com \
  --no-allow-unauthenticated \
  --max-instances 3 \
  --set-env-vars "LANDING_BUCKET=shopwave-519121-landing,PROCESSED_BUCKET=shopwave-519121-processed,REJECTED_BUCKET=shopwave-519121-rejected,RAW_TABLE=shopwave-519121.raw.store_sales"
```

![Validator deployed](evidence/02-batch/07-validator-deployed.png)

### 2026-12-29: File arrival trigger

A new file in `landing` sends a notification to Pub/Sub, and Pub/Sub calls the validator.

| Resource | Name | Detail |
|---|---|---|
| Topic | `landing-files` | Receives the `OBJECT_FINALIZE` notifications from the bucket |
| Service account | `pubsub-invoker` | Can only call the `validator` service (Cloud Run Invoker) |
| Push subscription | `landing-files-validator` | 5 minutes to respond; retries wait from 10 seconds up to 5 minutes |

- **Status:** created and verified

![Topic and bucket notification](evidence/02-batch/08-bucket-notification.png)
![Service account for Pub/Sub](evidence/02-batch/09-pubsub-invoker.png)
![Push subscription](evidence/02-batch/10-push-subscription.png)

### 2026-12-29: First end-to-end test

One valid and one invalid file uploaded to `landing`.

| File | Expected | Result |
|---|---|---|
| `sales_S001_2026-12-27.csv` | Loaded, 200 rows | 200 rows in BigQuery, file in `processed` |
| `sales_S902_2026-12-27.csv` (negative quantity) | Rejected | File and error report in `rejected`, no rows in BigQuery |

- **Status:** passed

![First end-to-end test](evidence/02-batch/11-first-end-to-end-test.png)

### 2026-12-29: Full batch test

All nine sample files went through the pipeline. The result matches `sample_data/manifest.csv`.

| Files | Expected | Result |
|---|---|---|
| 3 valid | 600 rows | 600 rows in BigQuery (200 per file), 3 files in `processed` |
| 6 invalid | 0 rows | 0 rows in BigQuery, 6 files in `rejected`, each with an error report |

- **Status:** passed. The Composer DAG for the daily steps is still pending (stage 6)

![Files in each bucket](evidence/02-batch/12-full-test-buckets.png)
![Error reports and row counts](evidence/02-batch/13-full-test-results.png)
