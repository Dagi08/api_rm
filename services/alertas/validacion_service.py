from datetime import date, timedelta

import pandas as pd

from db.database import get_connection
from db.database_negocio import get_connection_negocio
from services.alertas.correo_client import enviar_correo
from services.alertas.validacion_queries import QUERY_RIESGO_VAL, QUERY_NEGOCIO_VAL

# Columna con la que se cruzan ambos resultados
COL_SOLICITUD = "solicitud"


def _consultar_df(get_conn, query: str, params: tuple) -> pd.DataFrame:
    conn = get_conn()
    cursor = conn.cursor()

    try:
        cursor.execute(query, params)

        columns = [column[0] for column in cursor.description]
        rows = cursor.fetchall()

        return pd.DataFrame.from_records([tuple(row) for row in rows], columns=columns)

    finally:
        cursor.close()
        conn.close()


def _columna_solicitud(df: pd.DataFrame, origen: str) -> str:
    # Busca la columna sin importar mayusculas (Solicitud, SOLICITUD, ...)
    for col in df.columns:
        if col.lower() == COL_SOLICITUD:
            return col

    raise Exception(f"No se encontró la columna '{COL_SOLICITUD}' en {origen}. Columnas: {list(df.columns)}")


def _query_con_valores(query: str, params: tuple) -> str:
    # Solo para mostrar: reemplaza cada ? por su valor (se ejecuta siempre parametrizada)
    for valor in params:
        query = query.replace("?", str(valor), 1)

    return query.strip()


def _fecha_proceso(fecha: date | None) -> date:
    # Si no se envia fecha, toma el dia anterior
    return fecha or (date.today() - timedelta(days=1))


def consultar_riesgo_val(fecha: date | None = None) -> dict:
    """df_riesgo_val: solicitudes del servidor Riesgos (linked server) de la fecha indicada"""

    fecha = _fecha_proceso(fecha)
    params = (fecha.year, fecha.month, fecha.day)

    return {
        "fecha": fecha,
        "query": _query_con_valores(QUERY_RIESGO_VAL, params),
        "df": _consultar_df(get_connection, QUERY_RIESGO_VAL, params),
    }


def consultar_negocio_val(fecha: date | None = None) -> dict:
    """df_val_negocio: SOL_TPO_GES del cod_mes de la fecha indicada"""

    fecha = _fecha_proceso(fecha)
    cod_mes = int(fecha.strftime("%Y%m"))
    params = (cod_mes,)

    return {
        "fecha": fecha,
        "cod_mes": cod_mes,
        "query": _query_con_valores(QUERY_NEGOCIO_VAL, params),
        "df": _consultar_df(get_connection_negocio, QUERY_NEGOCIO_VAL, params),
    }


def generar_validacion(fecha: date | None = None) -> dict:
    """
    1. df_riesgo_val: solicitudes del servidor Riesgos de la fecha indicada
    2. df_val_negocio: SOL_TPO_GES del cod_mes de esa fecha
    3. df_final_val: solicitudes de riesgo que NO estan en negocio
    """

    riesgo = consultar_riesgo_val(fecha)
    negocio = consultar_negocio_val(riesgo["fecha"])

    df_riesgo_val = riesgo["df"]
    df_val_negocio = negocio["df"]

    df_final_val = df_riesgo_val

    if not df_riesgo_val.empty and not df_val_negocio.empty:
        col_riesgo = _columna_solicitud(df_riesgo_val, "df_riesgo_val")
        col_negocio = _columna_solicitud(df_val_negocio, "df_val_negocio")

        # Se comparan como texto para evitar diferencias de tipo (int vs varchar)
        sol_negocio = set(df_val_negocio[col_negocio].astype(str).str.strip())
        encontrados = df_riesgo_val[col_riesgo].astype(str).str.strip().isin(sol_negocio)
        df_final_val = df_riesgo_val[~encontrados]

    return {
        "fecha": riesgo["fecha"],
        "cod_mes": negocio["cod_mes"],
        "df_riesgo_val": df_riesgo_val,
        "df_val_negocio": df_val_negocio,
        "df_final_val": df_final_val.reset_index(drop=True),
    }


def armar_correo(resultado: dict) -> tuple[str, str]:
    df_final_val = resultado["df_final_val"]
    fecha = resultado["fecha"].strftime("%d/%m/%Y")

    asunto = f"Alerta validación solicitudes {fecha} - {len(df_final_val)} no encontradas en Negocio"

    if df_final_val.empty:
        tabla = "<p>No hay solicitudes pendientes: todas se encontraron en Negocio.</p>"
    else:
        tabla = df_final_val.to_html(index=False, na_rep="", border=1, justify="left")

    html = f"""
    <html>
    <body style="font-family: Calibri, Arial, sans-serif; font-size: 13px;">
        <p>Resultado del proceso de validación de solicitudes.</p>
        <ul>
            <li><b>Fecha de creación:</b> {fecha}</li>
            <li><b>Cod. mes Negocio:</b> {resultado["cod_mes"]}</li>
            <li><b>Solicitudes en Riesgos:</b> {len(resultado["df_riesgo_val"])}</li>
            <li><b>Registros en Negocio:</b> {len(resultado["df_val_negocio"])}</li>
            <li><b>Solicitudes no encontradas en Negocio:</b> {len(df_final_val)}</li>
        </ul>
        {tabla}
    </body>
    </html>
    """

    return asunto, html


def ejecutar_validacion(fecha: date | None = None) -> dict:
    """
    Proceso completo: genera el df_final_val y lo envia por correo (con CSV adjunto)
    """

    resultado = generar_validacion(fecha)
    asunto, html = armar_correo(resultado)

    df_final_val = resultado["df_final_val"]
    nombre_csv = f"validacion_{resultado['fecha'].strftime('%Y%m%d')}.csv"
    csv = df_final_val.to_csv(index=False).encode("utf-8-sig")

    enviar_correo(asunto, html, [(nombre_csv, csv, "text/csv")])

    return {
        "success": True,
        "fecha": resultado["fecha"].isoformat(),
        "solicitudes_no_encontradas": len(df_final_val),
        "asunto": asunto
    }


if __name__ == "__main__":
    # Ejecucion programada (Programador de tareas de Windows):
    # uv run python -m services.alertas.validacion_service
    print(ejecutar_validacion())
