# API RM

API en FastAPI que se consume desde Power Automate (conector personalizado). Expone:

- **Modelos de score** (`/modelos`): calculan puntaje y score llamando a la API interna de predicción.
- **Consultas a base de datos** (`/query`): SELECT, UPDATE e INSERT sobre las instancias de **Riesgo** y **Negocio**.
- **Alertas** (`/alertas`): proceso de validación de solicitudes que envía el resultado por correo (Outlook).
- **Stored procedures**, **SUNAT**, **AFP** y **cálculos de ventas**.

Puerto: `8006` · Documentación interactiva (Swagger): `/docs`

---

## Instalación y ejecución

Requiere Python 3.11+, [uv](https://docs.astral.sh/uv/) y el driver ODBC de SQL Server.

```bash
uv sync
uv run playwright install chromium   # solo para SUNAT y AFP
uv run python main.py                # levanta en el puerto 8006
```

Los logs se guardan en `logs/app.log` (rotación diaria, 30 días). Cada petición registra ruta, método, estado y duración.

## Variables de entorno (`.env`)

| Variable | Uso |
|---|---|
| `DB_DRIVER`, `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_EXTRA_PARAMS` | Instancia de **Riesgo** |
| `NEG_DB_DRIVER`, `NEG_DB_HOST`, `NEG_DB_PORT`, `NEG_DB_NAME`, `NEG_DB_USER`, `NEG_DB_PASSWORD`, `NEG_DB_EXTRA_PARAMS` | Instancia de **Negocio** |
| `CORE_URL` | API interna que genera la predicción (devuelve `base_prediccion_id`) |
| `PRED_URL_TEMPLATE` | API interna que devuelve el resultado; usa `{id}` como marcador |
| `SF_ACCOUNT`, `SF_USER` | Cuenta y usuario de **Snowflake** |
| `SF_PRIVATE_KEY_PATH` | Ruta del archivo de la llave privada RSA (`.p8` / `.pem`) para Snowflake |
| `SF_PRIVATE_KEY_PASSPHRASE` | Clave de la llave privada (solo si está cifrada) |
| `SF_WAREHOUSE`, `SF_DATABASE`, `SF_SCHEMA`, `SF_ROLE` | Contexto por defecto de la sesión de Snowflake |
| `SMTP_HOST`, `SMTP_PORT` | Servidor de correo (por defecto `smtp.gmail.com` y `587`) |
| `SMTP_USER`, `SMTP_PASSWORD` | Cuenta de Gmail que envía las alertas. `SMTP_PASSWORD` es una **contraseña de aplicación** de Google (16 letras, sin espacios), no la contraseña de la cuenta |
| `SMTP_REMITENTE` | Dirección que aparece como remitente (opcional; por defecto `SMTP_USER`) |
| `ALERTA_DESTINATARIOS` | Destinatarios de las alertas, separados por coma |

Si no se definen usuario y contraseña de una base, se usa autenticación de Windows (`Trusted_Connection`).

Para probar la conexión a Snowflake (muestra usuario, rol, warehouse, base y esquema de la sesión):

```bash
uv run python -m db.database_snowflake
```

`DB_NAME` y `NEG_DB_NAME` son solo la base por defecto: para usar otra base de la misma instancia no hace falta otra conexión, basta con escribir `base.esquema.tabla` en la consulta (ver más abajo).

---

## Estructura

```
main.py                 App, middleware de tiempos y logging
core/config.py          Variables de entorno
db/                     Conexiones (database.py = Riesgo, database_negocio.py = Negocio, database_snowflake.py = Snowflake)
models/                 Modelos Pydantic de los requests
routers/                Endpoints
services/               Lógica de negocio
  modelos/core_client.py   Flujo común de los modelos de score
  query/query_builder.py   Construcción y validación de SELECT / UPDATE / INSERT
  alertas/                 Proceso de validación y envío de correo
    validacion_queries.py    Querys de Riesgo y Negocio
    validacion_service.py    Cruce de resultados y armado del correo
    correo_client.py         Envío por SMTP
```

---

## Endpoints

### Modelos de score — `/modelos`

Cada consulta hace 2 llamadas a la API interna: `POST CORE_URL` (crea la predicción) y `GET PRED_URL_TEMPLATE` (obtiene el resultado).

| Método | Ruta | Parámetros (query string) |
|---|---|---|
| GET | `/modelos/SCR_ADM_PJ_2024/` | `avg_por_cuo_ini` (0–100), `ant_lab` (años), `tip_mnd` (`PEN`/`USD`), `nom_zna` (`Sur`/`Centro_Lima`/`Selva_Norte`), `documento`, `tipo_documento`, `cod_mes` (`YYYYMM` o `YYYY-MM`) |
| GET | `/modelos/BHV_PN/` | `documento`, `tipo_documento` |
| GET | `/prediccion/` | Versión anterior de SCR_ADM_PJ_2024 (recibe departamento en `nombre_zona` y lo convierte a zona) |

Respuesta: `{"id_prediccion": ..., "puntaje": ..., "score": ...}`.
Para SCR_ADM_PJ_2024, un RUC que empieza en `10` devuelve `success: false` (no aplica score a persona natural con negocio).

### Consultas a base de datos — `/query/riesgo` y `/query/negocio`

Ambas instancias tienen los mismos endpoints (todos `POST`):

| Ruta | Qué hace | Body |
|---|---|---|
| `/` | SELECT armado por campos | `{"campos": [...], "tabla": "dbo.tabla", "condiciones": {"campo": valor}}` |
| `/ejecutar` | SELECT libre: el backend pone `SELECT` | `{"query": "* from dbo.tabla where id = 2"}` |
| `/update` | UPDATE libre: el backend pone `UPDATE` | `{"query": "dbo.tabla set campo = 'A' where id = 2"}` |
| `/insert` | INSERT libre: el backend pone `INSERT INTO` | `{"query": "dbo.tabla (campo1, campo2) values ('A', 2)"}` |

Respuestas:
- SELECT: `{"success": true, "rows": N, "data": [...]}`
- UPDATE / INSERT: `{"success": true, "rows_affected": N}` (si es `0`, no se tocó ninguna fila)

**Ejemplo** — insertar un registro en `exc_scr` de la base `riesgo`:

```json
POST /query/riesgo/insert
{
  "query": "riesgo.dbo.exc_scr (num_sol, periodo, Cod_mes) values ('12345', '2026-11-10', '202611')"
}
```

**Reglas de las consultas libres**

- Otra base de la misma instancia: `base.esquema.tabla` (ej. `riesgo.dbo.exc_scr`). No se acepta `base..tabla`.
- `/update` exige `WHERE` (no se puede actualizar la tabla completa).
- `/insert` exige la lista de campos y `VALUES` (no permite `INSERT ... SELECT`).
- No se aceptan `;` ni comentarios (`--`, `/*`).
- Se rechazan palabras peligrosas (`DROP`, `DELETE`, `EXEC`, `TRUNCATE`, etc.). La revisión es sobre **todo el texto**, incluidos los valores: un valor como `'DELETE pendiente'` se rechaza.
- Los textos y fechas van entre comillas simples. Una comilla dentro de un valor se duplica: `O''Brien`.
- Fechas: `'YYYY-MM-DD'` para columnas `date`/`datetime2`; `'YYYYMMDD'` para `datetime`.

Códigos de error: `400` validación de la consulta, `422` body inválido, `500` error de SQL Server.

**Armar el `query` en Power Automate** (las comillas simples se escriben dobles):

```
concat('riesgo.dbo.exc_scr (num_sol, periodo, Cod_mes) values (''', variables('num_sol'), ''', ''', variables('periodo'), ''', ''', variables('cod_mes'), ''')')
```

### Alertas de validación — `/alertas/validacion`

Compara las solicitudes de una **semana** (lunes a domingo) en **Riesgo** contra las registradas en **Negocio**, cruza las que faltan con **Snowflake** y envía el resultado por correo con un Excel adjunto. Las tres querys usan la misma semana.

1. `df_riesgo_val`: solicitudes del servicio `26201` con categoría laboral `1`, `4` o `5`, con `fech_creacion` dentro de la semana (servidor de Riesgo).
2. `df_val_negocio`: `Negocio.dbo.SOL_TPO_GES` con `Est_Ing = 'Credimaf'` y los `cod_mes` de la semana; si la semana cruza de mes, se consultan los dos (servidor de Negocio).
3. `df_final_val`: filas de `df_riesgo_val` cuya `solicitud` **no** está en `df_val_negocio`.
4. `df_snowflake`: `DB_DEV.SC_SLV_RIESGOS.AGT_SAGI_BT_SOLICITUD` (con el nombre de `AGT_SAGI_BT_PERSONA`) con `FECHA_CARGA` dentro de la semana.
5. `df_snowflake_val`: `df_snowflake` sin las instancias que están en `df_val_negocio` (el mismo filtro que se aplica a Riesgo).
6. Comparación: `df_final_val.solicitud` contra `df_snowflake_val.INSTANCIA`.

| Método | Ruta | Qué hace |
|---|---|---|
| GET | `/alertas/validacion/query-riesgo` | Ejecuta solo la query de Riesgos y devuelve `df_riesgo_val` |
| GET | `/alertas/validacion/query-negocio` | Ejecuta solo la query de Negocio y devuelve `df_val_negocio` |
| GET | `/alertas/validacion/query-snowflake` | Ejecuta solo la query de Snowflake y devuelve `df_snowflake` |
| GET | `/alertas/validacion/query-riesgo/csv` | Descarga en CSV el resultado completo de la query de Riesgos |
| GET | `/alertas/validacion/query-negocio/csv` | Descarga en CSV el resultado completo de la query de Negocio |
| GET | `/alertas/validacion/query-snowflake/csv` | Descarga en CSV el resultado completo de la query de Snowflake |
| GET | `/alertas/validacion/preview` | Devuelve el `df_final_val` en JSON y el resumen de la comparación con Snowflake, sin enviar correo |
| GET | `/alertas/validacion/excel` | Descarga el Excel que se adjunta en el correo, sin enviarlo |
| GET | `/alertas/validacion/preview-correo` | Muestra en HTML el correo tal como se enviaría, sin enviarlo |
| POST | `/alertas/validacion/ejecutar` | Ejecuta el proceso y envía el correo, con el Excel adjunto |
| POST | `/alertas/validacion/enviar-prueba` | Envía el mismo correo con `[PRUEBA]` en el asunto. Parámetro opcional `destinatarios` (separados por coma); si no se envía, usa `ALERTA_DESTINATARIOS` |

Parámetro opcional `fecha` (`YYYY-MM-DD`) en todos los endpoints: **cualquier día** de la semana a validar; se toma la semana de lunes a domingo que lo contiene. Si no se envía, se usa el día anterior: ejecutado un lunes, valida la semana anterior completa; ejecutado otro día, la semana en curso hasta ese momento.

```
GET /alertas/validacion/preview?fecha=2026-11-11      -> semana del 09/11/2026 al 15/11/2026
```

**Pruebas con un rango de fechas — `/alertas/validacion-rango`.** Ejecutan la misma validación, pero con un rango libre en vez de la semana. No cambian el proceso semanal.

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/alertas/validacion-rango/preview` | Resumen y `df_final_val` del rango, sin enviar correo |
| GET | `/alertas/validacion-rango/excel` | Descarga el Excel del rango |
| GET | `/alertas/validacion-rango/preview-correo` | Muestra el correo del rango, sin enviarlo |
| POST | `/alertas/validacion-rango/enviar-prueba` | Envía el correo del rango con `[PRUEBA]` en el asunto (parámetro opcional `destinatarios`) |

Parámetros opcionales: `fecha_inicio` (por defecto, el lunes de esta semana) y `fecha_fin` (por defecto, hoy; el día se incluye completo). Si `fecha_inicio` es mayor que `fecha_fin`, responde `400`.

```
GET /alertas/validacion-rango/preview                                              -> del lunes de esta semana a hoy
GET /alertas/validacion-rango/preview?fecha_inicio=2026-11-25&fecha_fin=2026-12-02 -> del 25/11/2026 al 02/12/2026
```

Respuesta de `/preview`: `{"fecha_inicio", "fecha_fin", "cod_meses", "rows_riesgo", "rows_negocio", "rows_final", "resumen_snowflake": {...}, "data": [...]}`.

**Resumen de la comparación con Snowflake.** La comparación y la diferencia se hacen con valores **únicos**: si una solicitud o instancia tiene varias filas, se toma la más reciente (`fech_creacion` en Riesgo, `FECHA_CARGA` en Snowflake).

| Indicador | Significado |
|---|---|
| `filas_df_final` | Filas de `df_final_val` |
| `solicitudes_unicas_df_final` | Solicitudes distintas en `df_final_val` |
| `solicitudes_duplicadas_df_final` | Solicitudes que aparecen en más de una fila |
| `filas_duplicadas_df_final` | Filas sobrantes por esas repeticiones (`filas - únicas`) |
| `filas_snowflake_original` | Filas que trajo la query de Snowflake, antes de quitar las de Negocio |
| `instancias_quitadas_por_negocio` | Instancias de Snowflake que se quitaron por estar en Negocio |
| `filas_snowflake`, `instancias_unicas_snowflake`, `instancias_duplicadas_snowflake`, `filas_duplicadas_snowflake` | Lo mismo que para `df_final_val`, sobre `df_snowflake_val` (ya sin Negocio) |
| `diferencia` | `solicitudes_unicas_df_final - instancias_unicas_snowflake` |
| `en_ambos` | Solicitudes que están en los dos |
| `faltan_en_snowflake` | Solicitudes de `df_final_val` que no están en Snowflake |
| `solo_en_snowflake` | Instancias de Snowflake que no están en `df_final_val` |

**Excel** (`validacion_<lunes>_<domingo>.xlsx`, ej. `validacion_20261109_20261115.xlsx`), una hoja por cada uno:

| Hoja | Contenido |
|---|---|
| `resumen` | Los indicadores de la tabla anterior |
| `df_final_val` | Solicitudes de Riesgo no encontradas en Negocio (todas las filas, con repeticiones) |
| `snowflake` | Resultado de la query de Snowflake sin las instancias que están en Negocio (`df_snowflake_val`, todas las filas) |
| `snowflake_en_negocio` | Filas de Snowflake que se quitaron por estar en Negocio |
| `union` | Ambos df unidos por `clave_cruce`, una fila por solicitud/instancia; la columna `estado` indica `ambos`, `solo_df_final` o `solo_snowflake` |
| `faltan_en_snowflake` | Solicitudes de `df_final_val` que no están en Snowflake (una fila por solicitud) |
| `solo_en_snowflake` | Instancias de Snowflake que no están en `df_final_val` (una fila por instancia) |

Una solicitud se repite en `df_final_val` porque en Riesgo se evalúa varias veces (cada evaluación tiene su propio `ident_pwc_solicitud`) y porque el cliente puede tener más de un empleador (`ruc_empleador`).

**Correo.** La condición principal es `faltan_en_snowflake`:

- **Mayor a 0** → asunto `[ALERTA] Snowflake: N solicitudes sin cargar | Semana ...` y aviso en rojo para revisar el proceso que inserta los datos en Snowflake.
- **Igual a 0** → asunto `[OK] Validación Snowflake | Semana ...` y aviso en verde.

El cuerpo incluye los indicadores principales, el resultado de la comparación, la tabla de solicitudes faltantes (hasta 50; el resto en la hoja `faltan_en_snowflake`) y el detalle de cada paso del proceso. Usa tablas con estilos en línea para que se vea igual en Outlook y Gmail. `/preview-correo` lo muestra con el asunto en una barra superior.

**Validar cada query por separado**

`/query-riesgo`, `/query-negocio` y `/query-snowflake` aceptan además `limite` (por defecto `100`): máximo de filas que se muestran. `rows` siempre indica el total de filas que trajo la query. Los CSV (`/csv`) traen todas las filas, separadas por `;`.

```
GET /alertas/validacion/query-riesgo?fecha=2026-11-11&limite=1000
```

```json
{
  "success": true,
  "fecha_inicio": "2026-11-09",
  "fecha_fin": "2026-11-15",
  "query": "select a.solicitud, ... and a.fech_creacion >= '2026-11-09 00:00:00' and a.fech_creacion < '2026-11-16 00:00:00' ...",
  "rows": 25,
  "columnas": ["solicitud", "..."],
  "data": [ ... ]
}
```

```
GET /alertas/validacion/query-negocio?fecha=2026-11-11&limite=1000
```

```json
{
  "success": true,
  "fecha_inicio": "2026-11-09",
  "fecha_fin": "2026-11-15",
  "cod_meses": [202611],
  "query": "select num_sol as 'solicitud' from [Negocio].[dbo].[SOL_TPO_GES] where cod_mes in (202611) and Est_Ing = 'Credimaf'",
  "rows": 3400,
  "columnas": ["solicitud"],
  "data": [ ... ]
}
```

`query` es el SQL que se ejecutó, con los valores ya reemplazados: se puede copiar y correr en SSMS para comparar el resultado. La query de Riesgos se ejecuta en la instancia de Riesgo (`DB_*`), que accede por linked server a `[MAFLISTSQL01,64581]`; la de Negocio, en la instancia de Negocio (`NEG_DB_*`).

Sirve para revisar el nombre de la columna de solicitud en Negocio y si los valores tienen el mismo formato en ambas bases antes de enviar el correo.

**Notas**

- El cruce usa la columna `solicitud` en ambos resultados (sin importar mayúsculas) y compara los valores como texto. Si en una base vienen con ceros a la izquierda y en la otra no, no coinciden.
- El cruce con Snowflake usa `INSTANCIA` y también compara como texto.
- Riesgo filtra la semana por `fech_creacion` (fecha de la evaluación) y Snowflake por `FECHA_CARGA`. Una solicitud evaluada el domingo y cargada en Snowflake el lunes queda en semanas distintas y puede aparecer como faltante.
- Aunque no haya solicitudes pendientes, el correo se envía con el resumen.
- Si Gmail responde con un error de autenticación (`535`), revisar que `SMTP_PASSWORD` sea una contraseña de aplicación (requiere la verificación en 2 pasos activa en la cuenta).
- Los correos enviados desde un Gmail a un dominio de empresa pueden llegar a spam o cuarentena.

**Ejecución semanal (lunes)** con el Programador de tareas de Windows, desde la carpeta del proyecto:

```
schtasks /create /tn "Alerta Validacion" /sc weekly /d MON /st 08:00 /tr "cmd /c cd /d <ruta_del_proyecto> && uv run python -m services.alertas.validacion_service"
```

### Stored procedures — `/sp`

| Método | Ruta | Parámetros | SP |
|---|---|---|---|
| GET | `/sp/prueba` | `num_doc`, `tipo_doc` | `dbo.sp_PruebaNet` |
| GET | `/sp/netall` | `num_ruc`, `tipo_doc` | `dbo.sp_NetAll` |

El documento se valida (solo números, máx. 12) y se completa con ceros a la izquierda. En `/netall`, un RUC `10...` se convierte al DNI contenido.

### SUNAT — `/sunat`

| Método | Ruta | Parámetros |
|---|---|---|
| GET | `/sunat/` | `ruc` (11 dígitos), `orden` — verificación de pagos por formulario |

### AFP — `/agentesw`

| Método | Ruta | Parámetros |
|---|---|---|
| POST | `/agentesw/afp` | `tip_doc`, `num_doc`, `ape_pa`, `ape_ma`, `primer_nom`, `segundo_nom` (opcional) |

Consulta la situación previsional en la SBS.

### Cálculos — `/calculos`

| Método | Ruta | Body |
|---|---|---|
| POST | `/calculos/average_sales` | `{"ventas": [{"periodo": "202601", "monto": 1000}, ...]}` |

Calcula promedios de ventas; requiere al menos 3 periodos y rellena los meses faltantes.

---

## Notas para Power Automate

- Las rutas que terminan en `/` (ej. `/modelos/BHV_PN/`) deben llamarse con la barra final; sin ella FastAPI responde una redirección 307.
- Si una acción se repite varias veces, revisar la **directiva de reintentos** de la acción en el flujo: Power Automate reintenta ante errores 5xx o tiempo de espera, y en los modelos cada reintento crea una predicción nueva.
