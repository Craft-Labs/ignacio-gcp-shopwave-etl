# Resources created in GCP

Add each resource here when it is created. At the end, this is the list of what to delete.
Do not include keys, emails or billing details.

| Service | Name | Configuration and reason | Deleted |
|---|---|---|---|
| Cloud Storage | `shopwave-519121-landing` | `us-central1`, Standard, deletes after 30 days. Entry point for the CSVs | [ ] |
| Cloud Storage | `shopwave-519121-processed` | `us-central1`, Standard. Files already loaded | [ ] |
| Cloud Storage | `shopwave-519121-rejected` | `us-central1`, Standard. Invalid files | [ ] |
| BigQuery | dataset `raw` | `us-central1`, no table expiration. Data as received | [ ] |
| BigQuery | dataset `staging` | `us-central1`, no table expiration. Clean data | [ ] |
| BigQuery | dataset `curated` | `us-central1`, no table expiration. Dashboard tables | [ ] |
| BigQuery | table `raw.store_sales` | Partitioned by `sale_date`, clustered by `store_id`. Store sales | [ ] |
| IAM | service account `validator-sa` | Runs the validator. No keys | [ ] |
| Cloud Run | service `validator` | `us-central1`, private, up to 3 instances | [ ] |
| Artifact Registry | repository `cloud-run-source-deploy` | `us-central1`. Created by the deploy, stores the images | [ ] |
| Cloud Storage | source bucket created by the deploy | Holds the uploaded source code. Look for `run-sources-` in the bucket list | [ ] |
| Pub/Sub | topic `landing-files` | File notifications from `landing` | [ ] |
| Pub/Sub | subscription `landing-files-validator` | Push to the validator, never expires | [ ] |
| Cloud Storage | notification on `landing` | Sends `OBJECT_FINALIZE` to `landing-files`. Deleted along with the bucket | [ ] |
| IAM | service account `pubsub-invoker` | Lets Pub/Sub call the validator. No keys | [ ] |
