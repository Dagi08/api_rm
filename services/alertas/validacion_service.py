from datetime import date, datetime, timedelta
from io import BytesIO

import pandas as pd

from db.database import get_connection
from db.database_negocio import get_connection_negocio
from db.database_snowflake import get_connection_snowflake
from services.alertas.correo_client import enviar_correo
from services.alertas.validacion_queries import QUERY_RIESGO_VAL, QUERY_NEGOCIO_VAL, QUERY_SNOWFLAKE_VAL

# Columna con la que se cruzan ambos resultados
COL_SOLICITUD = "solicitud"

# Columna de Snowflake que se compara con la solicitud de df_final_val
COL_INSTANCIA = "instancia"


def _consultar_df(get_conn, query: str, params: tuple | None = None) -> pd.DataFrame:
    conn = get_conn()
    cursor = conn.cursor()

    try:
        if params:
            cursor.execute(query, params)
        else:
            cursor.execute(query)

        columns = [column[0] for column in cursor.description]
        rows = cursor.fetchall()

        return pd.DataFrame.from_records([tuple(row) for row in rows], columns=columns)

    finally:
        cursor.close()
        conn.close()


def _buscar_columna(df: pd.DataFrame, nombre: str, origen: str) -> str:
    # Busca la columna sin importar mayusculas (Solicitud, SOLICITUD, ...)
    for col in df.columns:
        if col.lower() == nombre:
            return col

    raise Exception(f"No se encontró la columna '{nombre}' en {origen}. Columnas: {list(df.columns)}")


def _columna_solicitud(df: pd.DataFrame, origen: str) -> str:
    return _buscar_columna(df, COL_SOLICITUD, origen)


def _normalizar(serie: pd.Series) -> pd.Series:
    # Se comparan como texto para evitar diferencias de tipo (int vs varchar, 123 vs 123.0)
    return serie.astype(str).str.strip().str.replace(r"\.0$", "", regex=True)


def _query_con_valores(query: str, params: tuple) -> str:
    # Solo para mostrar: reemplaza cada ? / %s por su valor (se ejecuta siempre parametrizada)
    for valor in params:
        texto = str(valor) if isinstance(valor, int) else f"'{valor}'"
        marcador = "?" if "?" in query else "%s"
        query = query.replace(marcador, texto, 1)

    return query.strip()


def semana(fecha: date | None = None) -> tuple[date, date]:
    """
    Semana (lunes a domingo) que contiene a fecha.
    Si no se envia fecha, toma el dia anterior: ejecutado un lunes, valida la semana anterior completa
    """
    fecha = fecha or (date.today() - timedelta(days=1))
    inicio = fecha - timedelta(days=fecha.weekday())

    return inicio, inicio + timedelta(days=6)


def _rango(fecha: date | None) -> tuple[date, date, datetime, datetime]:
    # (lunes, domingo, desde, hasta) -> las querys usan: >= desde y < hasta (domingo + 1)
    inicio, fin = semana(fecha)
    desde = datetime.combine(inicio, datetime.min.time())
    hasta = datetime.combine(fin + timedelta(days=1), datetime.min.time())

    return inicio, fin, desde, hasta


def consultar_riesgo_val(fecha: date | None = None) -> dict:
    """df_riesgo_val: solicitudes del servidor Riesgos (linked server) de la semana de fecha"""

    inicio, fin, desde, hasta = _rango(fecha)
    params = (desde, hasta)

    return {
        "fecha_inicio": inicio,
        "fecha_fin": fin,
        "query": _query_con_valores(QUERY_RIESGO_VAL, params),
        "df": _consultar_df(get_connection, QUERY_RIESGO_VAL, params),
    }


def consultar_negocio_val(fecha: date | None = None) -> dict:
    """df_val_negocio: SOL_TPO_GES de los cod_mes de la semana de fecha (pueden ser 2 si cruza de mes)"""

    inicio, fin, _, _ = _rango(fecha)
    cod_meses = sorted({int((inicio + timedelta(days=i)).strftime("%Y%m")) for i in range(7)})
    query = QUERY_NEGOCIO_VAL.format(cod_meses=", ".join("?" * len(cod_meses)))
    params = tuple(cod_meses)

    return {
        "fecha_inicio": inicio,
        "fecha_fin": fin,
        "cod_meses": cod_meses,
        "query": _query_con_valores(query, params),
        "df": _consultar_df(get_connection_negocio, query, params),
    }


def consultar_snowflake_val(fecha: date | None = None) -> dict:
    """df_snowflake: solicitudes cargadas en Snowflake en la semana de fecha"""

    inicio, fin, desde, hasta = _rango(fecha)
    params = (desde, hasta)

    return {
        "fecha_inicio": inicio,
        "fecha_fin": fin,
        "query": _query_con_valores(QUERY_SNOWFLAKE_VAL, params),
        "df": _consultar_df(get_connection_snowflake, QUERY_SNOWFLAKE_VAL, params),
    }


def _una_fila_por_clave(df: pd.DataFrame, col_fecha: str) -> pd.DataFrame:
    """Deja una fila por _clave: la mas reciente segun col_fecha (si existe)"""
    col = next((c for c in df.columns if c.lower() == col_fecha), None)

    if col:
        df = df.sort_values(col, ascending=False, kind="stable")

    return df.drop_duplicates("_clave", keep="first")


def _conteo_claves(df: pd.DataFrame) -> tuple[int, int, int]:
    """(filas, claves unicas, claves que aparecen en mas de una fila)"""
    repeticiones = df["_clave"].value_counts()
    return len(df), len(repeticiones), int((repeticiones > 1).sum())


def comparar_con_snowflake(df_final_val: pd.DataFrame, df_snowflake: pd.DataFrame) -> dict:
    """
    Cruza df_final_val.solicitud con df_snowflake.INSTANCIA, usando solo valores unicos
    (si una solicitud/instancia tiene varias filas, se toma la mas reciente)
    - df_union: ambos df unidos, una fila por clave, con la columna 'estado' (ambos / solo_df_final / solo_snowflake)
    - df_faltan_snowflake: solicitudes de df_final_val que no estan en Snowflake
    - df_solo_snowflake: instancias de Snowflake que no estan en df_final_val
    """

    final = df_final_val.copy()
    snow = df_snowflake.copy()

    final["_clave"] = _normalizar(final[_columna_solicitud(final, "df_final_val")]) if not final.empty else pd.Series(dtype=str)
    snow["_clave"] = _normalizar(snow[_buscar_columna(snow, COL_INSTANCIA, "df_snowflake")]) if not snow.empty else pd.Series(dtype=str)

    filas_final, unicas_final, duplicadas_final = _conteo_claves(final)
    filas_snow, unicas_snow, duplicadas_snow = _conteo_claves(snow)

    # Una fila por solicitud (ultima evaluacion) y por instancia (ultima carga)
    final = _una_fila_por_clave(final, "fech_creacion")
    snow = _una_fila_por_clave(snow, "fecha_carga")

    claves_final = set(final["_clave"])
    claves_snow = set(snow["_clave"])

    df_union = final.merge(snow, on="_clave", how="outer", suffixes=("_riesgo", "_snowflake"), indicator="estado")
    df_union["estado"] = df_union["estado"].map({"both": "ambos", "left_only": "solo_df_final", "right_only": "solo_snowflake"})
    # La clave de cruce va primero (solicitud / INSTANCIA en texto)
    df_union = df_union.rename(columns={"_clave": "clave_cruce"})
    df_union = df_union[["clave_cruce", "estado"] + [c for c in df_union.columns if c not in ("clave_cruce", "estado")]]

    df_faltan_snowflake = final[~final["_clave"].isin(claves_snow)].drop(columns="_clave").reset_index(drop=True)
    df_solo_snowflake = snow[~snow["_clave"].isin(claves_final)].drop(columns="_clave").reset_index(drop=True)

    resumen = {
        "filas_df_final": filas_final,
        "solicitudes_unicas_df_final": unicas_final,
        "solicitudes_duplicadas_df_final": duplicadas_final,
        "filas_duplicadas_df_final": filas_final - unicas_final,
        "filas_snowflake": filas_snow,
        "instancias_unicas_snowflake": unicas_snow,
        "instancias_duplicadas_snowflake": duplicadas_snow,
        "filas_duplicadas_snowflake": filas_snow - unicas_snow,
        "en_ambos": len(claves_final & claves_snow),
        "faltan_en_snowflake": len(claves_final - claves_snow),
        "solo_en_snowflake": len(claves_snow - claves_final),
        "diferencia": unicas_final - unicas_snow,
    }

    return {
        "resumen": resumen,
        "df_union": df_union,
        "df_faltan_snowflake": df_faltan_snowflake,
        "df_solo_snowflake": df_solo_snowflake,
    }


def generar_validacion(fecha: date | None = None) -> dict:
    """
    Todo sobre la misma semana (lunes a domingo) que contiene a fecha:
    1. df_riesgo_val: solicitudes del servidor Riesgos
    2. df_val_negocio: SOL_TPO_GES de los cod_mes de la semana
    3. df_final_val: solicitudes de riesgo que NO estan en negocio
    4. df_snowflake: solicitudes cargadas en Snowflake
    5. df_snowflake_val: df_snowflake sin las instancias que estan en negocio
    6. comparacion: df_final_val vs df_snowflake_val (resumen, union y faltantes)
    """

    riesgo = consultar_riesgo_val(fecha)
    negocio = consultar_negocio_val(fecha)

    df_riesgo_val = riesgo["df"]
    df_val_negocio = negocio["df"]

    sol_negocio = set()
    if not df_val_negocio.empty:
        sol_negocio = set(_normalizar(df_val_negocio[_columna_solicitud(df_val_negocio, "df_val_negocio")]))

    df_final_val = df_riesgo_val

    if not df_riesgo_val.empty and sol_negocio:
        encontrados = _normalizar(df_riesgo_val[_columna_solicitud(df_riesgo_val, "df_riesgo_val")]).isin(sol_negocio)
        df_final_val = df_riesgo_val[~encontrados]

    df_final_val = df_final_val.reset_index(drop=True)

    # -------- SNOWFLAKE: se quitan tambien las instancias que estan en Negocio --------
    df_snowflake = consultar_snowflake_val(fecha)["df"]
    df_snowflake_val = df_snowflake
    df_snowflake_negocio = df_snowflake.iloc[0:0]

    if not df_snowflake.empty and sol_negocio:
        en_negocio = _normalizar(df_snowflake[_buscar_columna(df_snowflake, COL_INSTANCIA, "df_snowflake")]).isin(sol_negocio)
        df_snowflake_val = df_snowflake[~en_negocio].reset_index(drop=True)
        df_snowflake_negocio = df_snowflake[en_negocio].reset_index(drop=True)

    comparacion = comparar_con_snowflake(df_final_val, df_snowflake_val)

    instancias_negocio = 0
    if not df_snowflake_negocio.empty:
        instancias_negocio = _normalizar(df_snowflake_negocio[_buscar_columna(df_snowflake_negocio, COL_INSTANCIA, "df_snowflake")]).nunique()

    # Lo quitado de Snowflake por estar en Negocio va antes de los datos de Snowflake ya filtrado
    resumen = comparacion["resumen"]
    comparacion["resumen"] = {
        "filas_df_final": resumen["filas_df_final"],
        "solicitudes_unicas_df_final": resumen["solicitudes_unicas_df_final"],
        "solicitudes_duplicadas_df_final": resumen["solicitudes_duplicadas_df_final"],
        "filas_duplicadas_df_final": resumen["filas_duplicadas_df_final"],
        "filas_snowflake_original": len(df_snowflake),
        "instancias_quitadas_por_negocio": instancias_negocio,
        **{k: v for k, v in resumen.items() if k not in (
            "filas_df_final", "solicitudes_unicas_df_final", "solicitudes_duplicadas_df_final", "filas_duplicadas_df_final"
        )},
    }

    return {
        "fecha_inicio": riesgo["fecha_inicio"],
        "fecha_fin": riesgo["fecha_fin"],
        "cod_meses": negocio["cod_meses"],
        "df_riesgo_val": df_riesgo_val,
        "df_val_negocio": df_val_negocio,
        "df_final_val": df_final_val,
        "df_snowflake": df_snowflake,
        "df_snowflake_val": df_snowflake_val,
        "df_snowflake_negocio": df_snowflake_negocio,
        "comparacion": comparacion,
    }


def _para_excel(df: pd.DataFrame) -> pd.DataFrame:
    # Excel no acepta fechas con zona horaria (Snowflake las devuelve asi)
    df = df.copy()

    for col in df.columns:
        if isinstance(df[col].dtype, pd.DatetimeTZDtype):
            df[col] = df[col].dt.tz_localize(None)
        elif df[col].dtype == object:
            df[col] = df[col].map(lambda v: v.replace(tzinfo=None) if isinstance(v, datetime) and v.tzinfo else v)

    return df


def generar_excel(resultado: dict) -> bytes:
    """xlsx con el resumen, los 2 df, la union y los faltantes"""

    comparacion = resultado["comparacion"]

    df_resumen = pd.DataFrame(
        [{"indicador": k, "valor": v} for k, v in comparacion["resumen"].items()]
    )

    hojas = {
        "resumen": df_resumen,
        "df_final_val": resultado["df_final_val"],
        "snowflake": resultado["df_snowflake_val"],
        "snowflake_en_negocio": resultado["df_snowflake_negocio"],
        "union": comparacion["df_union"],
        "faltan_en_snowflake": comparacion["df_faltan_snowflake"],
        "solo_en_snowflake": comparacion["df_solo_snowflake"],
    }

    buffer = BytesIO()

    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        for nombre, df in hojas.items():
            _para_excel(df).to_excel(writer, sheet_name=nombre, index=False)

    return buffer.getvalue()


def nombre_excel(resultado: dict) -> str:
    return f"validacion_{resultado['fecha_inicio'].strftime('%Y%m%d')}_{resultado['fecha_fin'].strftime('%Y%m%d')}.xlsx"


def armar_correo(resultado: dict) -> tuple[str, str]:
    df_final_val = resultado["df_final_val"]
    resumen = resultado["comparacion"]["resumen"]
    df_faltan = resultado["comparacion"]["df_faltan_snowflake"]
    periodo = f"{resultado['fecha_inicio'].strftime('%d/%m/%Y')} al {resultado['fecha_fin'].strftime('%d/%m/%Y')}"

    asunto = f"Alerta validación solicitudes {periodo} - {resumen['faltan_en_snowflake']} no encontradas en Snowflake"

    if df_faltan.empty:
        tabla = "<p>No hay solicitudes faltantes: todas las de df_final_val se encontraron en Snowflake.</p>"
    else:
        tabla = "<p><b>Solicitudes que faltan en Snowflake:</b></p>" + df_faltan.to_html(index=False, na_rep="", border=1, justify="left")

    html = f"""
    <html>
    <body style="font-family: Calibri, Arial, sans-serif; font-size: 13px;">
        <p>Resultado del proceso de validación de solicitudes.</p>
        <ul>
            <li><b>Semana:</b> {periodo}</li>
            <li><b>Cod. mes Negocio:</b> {", ".join(str(m) for m in resultado["cod_meses"])}</li>
            <li><b>Solicitudes en Riesgos:</b> {len(resultado["df_riesgo_val"])}</li>
            <li><b>Registros en Negocio:</b> {len(resultado["df_val_negocio"])}</li>
            <li><b>Solicitudes no encontradas en Negocio (df_final_val):</b> {len(df_final_val)}</li>
        </ul>
        <p><b>Comparación con Snowflake (misma semana)</b></p>
        <ul>
            <li><b>df_final_val:</b> {resumen["filas_df_final"]} filas | {resumen["solicitudes_unicas_df_final"]} solicitudes únicas | {resumen["solicitudes_duplicadas_df_final"]} solicitudes duplicadas ({resumen["filas_duplicadas_df_final"]} filas repetidas)</li>
            <li><b>Snowflake (original):</b> {resumen["filas_snowflake_original"]} filas | {resumen["instancias_quitadas_por_negocio"]} instancias quitadas por estar en Negocio</li>
            <li><b>Snowflake (sin Negocio):</b> {resumen["filas_snowflake"]} filas | {resumen["instancias_unicas_snowflake"]} instancias únicas | {resumen["instancias_duplicadas_snowflake"]} instancias duplicadas ({resumen["filas_duplicadas_snowflake"]} filas repetidas)</li>
            <li><b>Diferencia (únicos):</b> {resumen["diferencia"]}</li>
            <li><b>En ambos:</b> {resumen["en_ambos"]}</li>
            <li><b>Faltan en Snowflake:</b> {resumen["faltan_en_snowflake"]}</li>
            <li><b>Solo en Snowflake:</b> {resumen["solo_en_snowflake"]}</li>
        </ul>
        {tabla}
        <p>El detalle completo está en el Excel adjunto.</p>
    </body>
    </html>
    """

    return asunto, html


def ejecutar_validacion(fecha: date | None = None) -> dict:
    """
    Proceso completo: genera la validacion y la envia por correo (con Excel adjunto)
    """

    resultado = generar_validacion(fecha)
    asunto, html = armar_correo(resultado)

    xlsx_mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    enviar_correo(asunto, html, [(nombre_excel(resultado), generar_excel(resultado), xlsx_mime)])

    return {
        "success": True,
        "fecha_inicio": resultado["fecha_inicio"].isoformat(),
        "fecha_fin": resultado["fecha_fin"].isoformat(),
        "resumen": resultado["comparacion"]["resumen"],
        "asunto": asunto
    }


if __name__ == "__main__":
    # Ejecucion programada (Programador de tareas de Windows):
    # uv run python -m services.alertas.validacion_service
    print(ejecutar_validacion())
