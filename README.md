# ShopWave ETL en GCP

ETL batch y en tiempo real para ShopWave, un retailer ficticio con tiendas físicas y venta online.

## Arquitectura propuesta

```
BATCH (tiendas)
CSV -> bucket landing -> Pub/Sub (aviso de archivo) -> Cloud Run (valida)
         archivo válido   -> BigQuery raw -> bucket processed
         archivo inválido -> bucket rejected

STREAMING (online)
Simulador -> Pub/Sub -> Cloud Run (valida) -> BigQuery raw
                          mensaje inválido -> dead-letter topic

DIARIO
Composer: raw -> staging -> controles de calidad -> curated -> reconciliación
Looker Studio lee solo curated
```

## Convenciones

| Cosa | Valor |
|---|---|
| Región | `us-central1` para todo |
| Buckets | `<PROJECT_ID>-landing`, `<PROJECT_ID>-processed`, `<PROJECT_ID>-rejected` |
| Datasets | `raw`, `staging`, `curated` |
| Archivos | `sales_<store_id>_<AAAA-MM-DD>.csv` |

## Reglas de validación del CSV

Si falla una regla se rechaza el archivo completo, para que nunca llegue una carga parcial al dashboard.

- El nombre respeta el formato y coincide con `store_id` y la fecha de cada fila.
- Están exactamente las columnas esperadas, sin campos vacíos, y hay al menos una fila.
- `transaction_id` no está vacío ni repetido.
- `quantity` es un entero mayor que 0 y `unit_price` un número mayor que 0.

## Datos de prueba

```
python sample_data/generate_sales.py --date 2026-12-27
```

Genera archivos en `sample_data/good/` y `sample_data/bad/`. `manifest.csv` indica cuántas filas
tiene cada uno y si debería aceptarse: es la base de la reconciliación.

## Estado

- [ ] 1. Base: buckets, datasets, service accounts, presupuesto
- [x] 2. Datos de prueba
- [ ] 3. Batch
- [ ] 4. Streaming y dead-letter
- [ ] 5. Staging, curated y reconciliación
- [ ] 6. DAG de Composer
- [ ] 7. Dashboard, evidencia y limpieza

El paso a paso con capturas está en [docs/bitacora.md](docs/bitacora.md) y los recursos creados se anotan en [docs/recursos.md](docs/recursos.md).
