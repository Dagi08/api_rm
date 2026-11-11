# API RM

API en FastAPI que se consume desde Power Automate (conector personalizado). Expone:

- **Modelos de score** (`/modelos`): calculan puntaje y score llamando a la API interna de predicción.
- **Consultas a base de datos** (`/query`): SELECT, UPDATE e INSERT sobre las instancias de **Riesgo** y **Negocio**.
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

Si no se definen usuario y contraseña de una base, se usa autenticación de Windows (`Trusted_Connection`).

`DB_NAME` y `NEG_DB_NAME` son solo la base por defecto: para usar otra base de la misma instancia no hace falta otra conexión, basta con escribir `base.esquema.tabla` en la consulta (ver más abajo).

---

## Estructura

```
main.py                 App, middleware de tiempos y logging
core/config.py          Variables de entorno
db/                     Conexiones (database.py = Riesgo, database_negocio.py = Negocio)
models/                 Modelos Pydantic de los requests
routers/                Endpoints
services/               Lógica de negocio
  modelos/core_client.py   Flujo común de los modelos de score
  query/query_builder.py   Construcción y validación de SELECT / UPDATE / INSERT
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
