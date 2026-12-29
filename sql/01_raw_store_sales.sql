-- Store sales exactly as received in the CSV: business fields stay as STRING.
-- Types are converted in staging.
CREATE TABLE IF NOT EXISTS `shopwave-519121.raw.store_sales` (
  transaction_id    STRING,
  store_id          STRING,
  sale_ts           STRING,
  product_id        STRING,
  product_name      STRING,
  category          STRING,
  quantity          STRING,
  unit_price        STRING,
  payment_method    STRING,
  sale_date         DATE      NOT NULL OPTIONS (description = "Date taken from the file name"),
  source_file       STRING    NOT NULL,
  source_generation INT64     NOT NULL OPTIONS (description = "File version in Cloud Storage"),
  ingested_at       TIMESTAMP NOT NULL
)
PARTITION BY sale_date
CLUSTER BY store_id
OPTIONS (description = "One row per sale and per load. If a file is uploaded again, staging uses the latest version.");
