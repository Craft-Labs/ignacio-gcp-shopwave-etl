-- Online orders as received from Pub/Sub: business fields stay as STRING.
-- Types are converted and duplicates removed in staging.
CREATE TABLE IF NOT EXISTS `shopwave-519121.raw.online_orders` (
  order_id       STRING,
  order_ts       STRING,
  customer_id    STRING,
  product_id     STRING,
  product_name   STRING,
  category       STRING,
  quantity       STRING,
  unit_price     STRING,
  payment_method STRING,
  status         STRING    OPTIONS (description = "completed or failed"),
  message_id     STRING    NOT NULL OPTIONS (description = "Pub/Sub message ID"),
  published_at   TIMESTAMP NOT NULL,
  ingested_at    TIMESTAMP NOT NULL
)
PARTITION BY DATE(published_at)
CLUSTER BY status
OPTIONS (description = "One row per delivered order event. Pub/Sub may deliver an event more than once.");
