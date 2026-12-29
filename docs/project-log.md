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
