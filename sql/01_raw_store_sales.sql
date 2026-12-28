-- Ventas de tiendas tal como llegaron en el CSV: los campos de negocio quedan como STRING.
-- Los tipos se convierten en staging.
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
  sale_date         DATE      NOT NULL OPTIONS (description = "Fecha del nombre del archivo"),
  source_file       STRING    NOT NULL,
  source_generation INT64     NOT NULL OPTIONS (description = "Versión del archivo en Cloud Storage"),
  ingested_at       TIMESTAMP NOT NULL
)
PARTITION BY sale_date
CLUSTER BY store_id
OPTIONS (description = "Una fila por venta y por carga. Si un archivo se vuelve a subir, staging usa la última versión.");
