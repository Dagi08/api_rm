from datetime import date, datetime, timedelta
from html import escape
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


# Snowflake se carga con un worker que encola las instancias y puede demorar en insertarlas,
# por eso su rango de FECHA_CARGA se extiende estos dias despues del domingo
DIAS_EXTRA_SNOWFLAKE = 2


def consultar_snowflake_val(fecha: date | None = None) -> dict:
    """df_snowflake: solicitudes cargadas en Snowflake en la semana de fecha + DIAS_EXTRA_SNOWFLAKE"""

    inicio, fin, desde, hasta = _rango(fecha)
    params = (desde, hasta + timedelta(days=DIAS_EXTRA_SNOWFLAKE))

    return {
        "fecha_inicio": inicio,
        "fecha_fin": fin,
        "fecha_fin_carga": fin + timedelta(days=DIAS_EXTRA_SNOWFLAKE),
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
    4. df_snowflake: solicitudes cargadas en Snowflake (semana + DIAS_EXTRA_SNOWFLAKE por la cola del worker)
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


# -------- CORREO (HTML con estilos en linea: compatible con Outlook y Gmail) --------

COLOR = {
    "marca": "#1F3864",
    "texto": "#262626",
    "suave": "#595959",
    "borde": "#D9D9D9",
    "cabecera": "#EEF2F8",
    "zebra": "#F7F9FC",
    "rojo": "#C00000",
    "rojo_fondo": "#FDECEA",
    "verde": "#2E7D32",
    "verde_fondo": "#E8F5E9",
    "ambar": "#B26A00",
}

# Columnas de df_final_val que se muestran en la tabla de faltantes (el resto va en el Excel)
COLUMNAS_FALTANTES = {
    "solicitud": "Solicitud",
    "ident_pwc_solicitud": "Id evaluación",
    "identificador": "Documento",
    "desc_respuesta": "Respuesta",
    "i815_categoria_laboral_desc": "Categoría laboral",
    "score_experian": "Score Experian",
    "fech_creacion": "Fecha evaluación",
}
MAX_FILAS_CORREO = 50


def _n(valor) -> str:
    return f"{valor:,}"


def _celda(valor) -> str:
    if valor is None or (isinstance(valor, float) and pd.isna(valor)) or valor is pd.NaT:
        return ""
    if isinstance(valor, (datetime, pd.Timestamp)):
        return valor.strftime("%d/%m/%Y %H:%M")
    if isinstance(valor, float) and valor.is_integer():
        return str(int(valor))
    return escape(str(valor))


def _unicos(df: pd.DataFrame, nombre: str) -> int:
    if df.empty:
        return 0
    return _normalizar(df[_buscar_columna(df, nombre, "df")]).nunique()


def _tabla(cabeceras: list[str], filas: list[list[str]], alinear_derecha: set[int] = frozenset()) -> str:
    th = "".join(
        f'<th align="{"right" if i in alinear_derecha else "left"}" style="padding:8px 10px;background:{COLOR["cabecera"]};'
        f'color:{COLOR["marca"]};font-size:12px;border-bottom:2px solid {COLOR["marca"]};">{c}</th>'
        for i, c in enumerate(cabeceras)
    )
    tr = ""
    for n, fila in enumerate(filas):
        fondo = COLOR["zebra"] if n % 2 else "#FFFFFF"
        tr += "<tr>" + "".join(
            f'<td align="{"right" if i in alinear_derecha else "left"}" style="padding:7px 10px;background:{fondo};'
            f'border-bottom:1px solid {COLOR["borde"]};font-size:12px;color:{COLOR["texto"]};">{v}</td>'
            for i, v in enumerate(fila)
        ) + "</tr>"

    return (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" '
            f'style="border-collapse:collapse;border:1px solid {COLOR["borde"]};">'
            f'<tr>{th}</tr>{tr}</table>')


def _tarjeta(titulo: str, valor: str, detalle: str, color: str) -> str:
    return (f'<td width="25%" valign="top" style="padding:6px;">'
            f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" '
            f'style="border:1px solid {COLOR["borde"]};border-top:4px solid {color};background:#FFFFFF;">'
            f'<tr><td style="padding:12px 10px;">'
            f'<div style="font-size:11px;color:{COLOR["suave"]};text-transform:uppercase;letter-spacing:.5px;">{titulo}</div>'
            f'<div style="font-size:26px;font-weight:bold;color:{color};padding:4px 0;">{valor}</div>'
            f'<div style="font-size:11px;color:{COLOR["suave"]};">{detalle}</div>'
            f'</td></tr></table></td>')


def _titulo_seccion(texto: str) -> str:
    return (f'<tr><td style="padding:22px 24px 8px;font-size:15px;font-weight:bold;color:{COLOR["marca"]};">'
            f'{texto}</td></tr>')


def armar_correo(resultado: dict) -> tuple[str, str]:
    resumen = resultado["comparacion"]["resumen"]
    df_faltan = resultado["comparacion"]["df_faltan_snowflake"]
    periodo = f"{resultado['fecha_inicio'].strftime('%d/%m/%Y')} al {resultado['fecha_fin'].strftime('%d/%m/%Y')}"
    faltan = resumen["faltan_en_snowflake"]
    alerta = faltan > 0

    # -------- ASUNTO --------
    if alerta:
        asunto = f"[ALERTA] Snowflake: {_n(faltan)} solicitudes sin cargar | Semana {periodo}"
    else:
        asunto = f"[OK] Validación Snowflake | Semana {periodo}"

    # -------- ESTADO --------
    if alerta:
        estado = (
            f'<td style="padding:16px 20px;background:{COLOR["rojo_fondo"]};border-left:6px solid {COLOR["rojo"]};">'
            f'<div style="font-size:16px;font-weight:bold;color:{COLOR["rojo"]};">'
            f'&#9888; ALERTA: {_n(faltan)} solicitud{"es" if faltan != 1 else ""} no se encuentra{"n" if faltan != 1 else ""} en Snowflake</div>'
            f'<div style="font-size:13px;color:{COLOR["texto"]};padding-top:6px;">'
            f'Snowflake tiene menos solicitudes que Riesgos para esta semana. '
            f'<b>Revisar el proceso que inserta los datos en Snowflake.</b> El detalle está en la tabla de abajo y en el Excel adjunto.</div></td>'
        )
    else:
        estado = (
            f'<td style="padding:16px 20px;background:{COLOR["verde_fondo"]};border-left:6px solid {COLOR["verde"]};">'
            f'<div style="font-size:16px;font-weight:bold;color:{COLOR["verde"]};">&#10004; Todo en orden</div>'
            f'<div style="font-size:13px;color:{COLOR["texto"]};padding-top:6px;">'
            f'Todas las solicitudes de Riesgos de la semana se encuentran en Snowflake.</div></td>'
        )

    # -------- INDICADORES PRINCIPALES --------
    tarjetas = (
        _tarjeta("Solicitudes Riesgos", _n(resumen["solicitudes_unicas_df_final"]), "sin las de Negocio", COLOR["marca"])
        + _tarjeta("Instancias Snowflake", _n(resumen["instancias_unicas_snowflake"]), "sin las de Negocio", COLOR["marca"])
        + _tarjeta("Faltan en Snowflake", _n(faltan), "requiere revisión" if alerta else "sin pendientes",
                   COLOR["rojo"] if alerta else COLOR["verde"])
        + _tarjeta("Solo en Snowflake", _n(resumen["solo_en_snowflake"]), "no están en Riesgos", COLOR["suave"])
    )

    # -------- DETALLE DEL PROCESO --------
    df_riesgo = resultado["df_riesgo_val"]
    df_negocio = resultado["df_val_negocio"]
    proceso = _tabla(
        ["Paso", "Fuente", "Filas", "Únicos"],
        [
            ["1. Solicitudes de la semana", "Riesgos", _n(len(df_riesgo)), _n(_unicos(df_riesgo, COL_SOLICITUD))],
            ["2. Registradas en Negocio", f'Negocio ({", ".join(str(m) for m in resultado["cod_meses"])})',
             _n(len(df_negocio)), _n(_unicos(df_negocio, COL_SOLICITUD))],
            ["3. Riesgos sin Negocio", "df_final_val", _n(resumen["filas_df_final"]), _n(resumen["solicitudes_unicas_df_final"])],
            [f"4. Cargadas en la semana + {DIAS_EXTRA_SNOWFLAKE} días (hasta "
             f"{(resultado['fecha_fin'] + timedelta(days=DIAS_EXTRA_SNOWFLAKE)).strftime('%d/%m/%Y')})", "Snowflake", _n(resumen["filas_snowflake_original"]),
             _n(resumen["instancias_unicas_snowflake"] + resumen["instancias_quitadas_por_negocio"])],
            ["5. Quitadas por estar en Negocio", "Snowflake", "", _n(resumen["instancias_quitadas_por_negocio"])],
            ["6. Snowflake sin Negocio", "Snowflake", _n(resumen["filas_snowflake"]), _n(resumen["instancias_unicas_snowflake"])],
        ],
        alinear_derecha={2, 3},
    )

    # -------- RESULTADO DE LA COMPARACION --------
    def _resaltado(valor: int, color: str) -> str:
        return f'<b style="color:{color};">{_n(valor)}</b>'

    diferencia = resumen["diferencia"]
    comparacion = _tabla(
        ["Indicador", "Cantidad"],
        [
            ["En ambos (Riesgos y Snowflake)", _resaltado(resumen["en_ambos"], COLOR["verde"])],
            ["Faltan en Snowflake", _resaltado(faltan, COLOR["rojo"] if alerta else COLOR["verde"])],
            ["Solo en Snowflake", _n(resumen["solo_en_snowflake"])],
            ["Diferencia (Riesgos − Snowflake, únicos)",
             _resaltado(diferencia, COLOR["rojo"] if diferencia > 0 else COLOR["texto"])],
            ["Solicitudes con varias filas en Riesgos", _n(resumen["solicitudes_duplicadas_df_final"])],
            ["Instancias con varias filas en Snowflake", _n(resumen["instancias_duplicadas_snowflake"])],
        ],
        alinear_derecha={1},
    )

    # -------- SOLICITUDES FALTANTES --------
    faltantes = ""
    if alerta:
        columnas = [c for c in df_faltan.columns if c.lower() in COLUMNAS_FALTANTES] or list(df_faltan.columns)
        cabeceras = [COLUMNAS_FALTANTES.get(c.lower(), c) for c in columnas]
        filas = [[_celda(v) for v in fila] for fila in df_faltan[columnas].head(MAX_FILAS_CORREO).itertuples(index=False)]
        nota = ""
        if len(df_faltan) > MAX_FILAS_CORREO:
            nota = (f'<div style="font-size:12px;color:{COLOR["ambar"]};padding-top:6px;">'
                    f'Se muestran {MAX_FILAS_CORREO} de {_n(len(df_faltan))}. La lista completa está en la hoja '
                    f'<b>faltan_en_snowflake</b> del Excel adjunto.</div>')
        faltantes = (_titulo_seccion("Solicitudes que faltan en Snowflake")
                     + f'<tr><td style="padding:0 24px;">{_tabla(cabeceras, filas)}{nota}</td></tr>')

    html = f"""<!DOCTYPE html>
<html lang="es">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"></head>
<body style="margin:0;padding:0;background:#F2F4F7;font-family:Segoe UI, Calibri, Arial, sans-serif;color:{COLOR["texto"]};">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#F2F4F7;">
<tr><td align="center" style="padding:24px 12px;">
<table role="presentation" width="720" cellpadding="0" cellspacing="0" style="max-width:720px;width:100%;background:#FFFFFF;border:1px solid {COLOR["borde"]};">

    <tr><td style="background:{COLOR["marca"]};padding:20px 24px;">
        <div style="font-size:20px;font-weight:bold;color:#FFFFFF;">Validación de carga en Snowflake</div>
        <div style="font-size:13px;color:#D6DEEB;padding-top:4px;">Semana del {periodo} &nbsp;|&nbsp; Riesgos vs Snowflake</div>
    </td></tr>

    <tr><td style="padding:20px 24px 0;">
        <table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr>{estado}</tr></table>
    </td></tr>

    <tr><td style="padding:14px 18px 0;">
        <table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr>{tarjetas}</tr></table>
    </td></tr>

    {_titulo_seccion("Resultado de la comparación")}
    <tr><td style="padding:0 24px;">{comparacion}</td></tr>

    {faltantes}

    {_titulo_seccion("Detalle del proceso")}
    <tr><td style="padding:0 24px;">{proceso}
        <div style="font-size:11px;color:{COLOR["suave"]};padding-top:6px;">
        La comparación se hace con solicitudes únicas. A Riesgos y a Snowflake se les quitan las solicitudes que ya están en Negocio.
        </div>
    </td></tr>

    <tr><td style="padding:24px;">
        <table role="presentation" width="100%" cellpadding="0" cellspacing="0">
        <tr><td style="padding:12px 14px;background:{COLOR["cabecera"]};font-size:12px;color:{COLOR["texto"]};">
            &#128206; Adjunto: <b>{nombre_excel(resultado)}</b> — resumen, Riesgos, Snowflake, unión y faltantes.
        </td></tr></table>
    </td></tr>

    <tr><td style="padding:14px 24px;border-top:1px solid {COLOR["borde"]};font-size:11px;color:#8C8C8C;">
        Correo generado automáticamente por el proceso de validación semanal. No responder a este mensaje.
    </td></tr>

</table>
</td></tr>
</table>
</body>
</html>"""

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


def enviar_prueba(fecha: date | None = None, destinatarios: str | None = None) -> dict:
    """
    Envia el mismo correo de la validacion con [PRUEBA] en el asunto, para ver como llega a la bandeja.
    destinatarios: correos separados por coma. Si no se envia, usa ALERTA_DESTINATARIOS
    """

    resultado = generar_validacion(fecha)
    asunto, html = armar_correo(resultado)
    asunto = f"[PRUEBA] {asunto}"

    xlsx_mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    enviar_correo(asunto, html, [(nombre_excel(resultado), generar_excel(resultado), xlsx_mime)], destinatarios)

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
