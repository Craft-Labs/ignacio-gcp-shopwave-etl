# Bitácora

Registro de lo hecho en GCP, con capturas. Un paso se marca como verificado solo cuando
hay una captura del recurso ya creado.

## Etapa 1: Base

### 2026-12-28: Proyecto

- **Project ID:** `shopwave-519121`
- **Estado:** creado; los buckets de abajo ya están en este proyecto

![Formulario del proyecto](evidencia/01-base/01-proyecto.png)

### 2026-12-28: Bucket `shopwave-519121-landing`

Recibe los CSV de las tiendas.

- **Estado:** creado y verificado

| Opción | Valor | Motivo |
|---|---|---|
| Ubicación | Region, `us-central1` (Iowa) | Misma región que el resto de los servicios |
| Clase | Standard | Los archivos se leen y mueven enseguida |
| Acceso público | Bloqueado | Son datos de ventas |
| Control de acceso | Uniform | Permisos solo con IAM; además lo exige la organización |
| Protección de datos | Soft delete, versionado y retención desactivados | Los datos de prueba se pueden regenerar |
| Lifecycle | Borrar objetos a los 30 días | Evita acumular archivos y costo |

![Nombre](evidencia/01-base/02-landing-nombre.png)
![Región](evidencia/01-base/06-landing-region.png)
![Clase de almacenamiento](evidencia/01-base/03-landing-clase.png)
![Control de acceso](evidencia/01-base/04-landing-acceso.png)
![Protección de datos](evidencia/01-base/05-landing-proteccion.png)
![Regla de lifecycle creada](evidencia/01-base/07-landing-lifecycle.png)

### 2026-12-28: Buckets `processed` y `rejected`

`processed` guarda los archivos ya cargados y `rejected` los que no pasan la validación.

- **Estado:** creados y verificados, con la misma región, clase y control de acceso que `landing`

![Los tres buckets creados](evidencia/01-base/08-buckets-creados.png)

### 2026-12-28: Datasets de BigQuery

| Dataset | Qué guarda |
|---|---|
| `raw` | Datos tal como llegaron |
| `staging` | Datos limpios, con tipos correctos y sin duplicados |
| `curated` | Tablas finales que lee el dashboard |

- **Estado:** creados y verificados en `us-central1`

```sql
SELECT schema_name, location, creation_time
FROM `shopwave-519121.region-us-central1.INFORMATION_SCHEMA.SCHEMATA`
ORDER BY schema_name;
```

![Datasets en el Explorer](evidencia/01-base/09-datasets-explorer.png)
![Región de cada dataset](evidencia/01-base/10-datasets-region.png)

### 2026-12-28: Alerta de presupuesto `shopwave-alert`

- **Tipo:** Alerts only. El tope de gasto (spend cap) solo cubre algunos servicios y Composer no aparece entre ellos.
- **Alcance:** proyecto `shopwave`, todos los servicios, mensual
- **Monto:** USD 100, con avisos al 25, 50, 75 y 100 % del gasto real
- **Créditos:** no se descuentan, para que el gasto cubierto por la prueba gratis también dispare avisos
- **Estado:** configurado, falta captura del presupuesto creado

![Alcance](evidencia/01-base/11-presupuesto-alcance.png)
![Umbrales](evidencia/01-base/12-presupuesto-umbrales.png)
