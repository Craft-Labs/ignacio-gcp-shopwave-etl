# Recursos creados en GCP

Anotar acá cada recurso al crearlo. Al final es la lista de lo que hay que borrar.
No poner claves, emails ni datos de facturación.

| Servicio | Nombre | Configuración elegida y por qué | Borrado |
|---|---|---|---|
| Cloud Storage | `shopwave-519121-landing` | `us-central1`, Standard, borra a los 30 días. Entrada de los CSV | [ ] |
| Cloud Storage | `shopwave-519121-processed` | `us-central1`, Standard. Archivos ya cargados | [ ] |
| Cloud Storage | `shopwave-519121-rejected` | `us-central1`, Standard. Archivos inválidos | [ ] |
| BigQuery | dataset `raw` | `us-central1`, sin vencimiento de tablas. Datos tal como llegaron | [ ] |
| BigQuery | dataset `staging` | `us-central1`, sin vencimiento de tablas. Datos limpios | [ ] |
| BigQuery | dataset `curated` | `us-central1`, sin vencimiento de tablas. Tablas para el dashboard | [ ] |
