import json
import re
from datetime import date
from html import escape

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import HTMLResponse, Response
from services.alertas.validacion_service import (
    generar_validacion, armar_correo, ejecutar_validacion, consultar_riesgo_val, consultar_negocio_val,
    consultar_snowflake_val, generar_excel, nombre_excel, enviar_prueba
)

router = APIRouter(prefix="/validacion", tags=["ALERTA VALIDACION"])

"""
fecha: cualquier dia de la semana a validar (YYYY-MM-DD). Se toma la semana de lunes a domingo que lo contiene.
Si no se envia, toma el dia anterior (ejecutado un lunes, valida la semana anterior completa).

"""

DESC_FECHA = "Cualquier día de la semana a validar (YYYY-MM-DD). Por defecto, el día anterior"


def _periodo(resultado: dict) -> dict:
    return {
        "fecha_inicio": resultado["fecha_inicio"].isoformat(),
        "fecha_fin": resultado["fecha_fin"].isoformat(),
    }


def _sufijo(resultado: dict) -> str:
    return f"{resultado['fecha_inicio'].strftime('%Y%m%d')}_{resultado['fecha_fin'].strftime('%Y%m%d')}"


@router.get("/preview")
def preview(fecha: date | None = Query(None, description=DESC_FECHA)):
    """Ejecuta las querys y devuelve el df_final_val, sin enviar correo"""
    try:
        resultado = generar_validacion(fecha)
        df_final_val = resultado["df_final_val"]

        return {
            "success": True,
            **_periodo(resultado),
            "cod_meses": resultado["cod_meses"],
            "rows_riesgo": len(resultado["df_riesgo_val"]),
            "rows_negocio": len(resultado["df_val_negocio"]),
            "rows_final": len(df_final_val),
            "resumen_snowflake": resultado["comparacion"]["resumen"],
            "data": json.loads(df_final_val.to_json(orient="records", date_format="iso"))
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


def _resumen_query(resultado: dict, limite: int) -> dict:
    df = resultado["df"]

    return {
        "success": True,
        **_periodo(resultado),
        "query": resultado["query"],
        "rows": len(df),
        "columnas": list(df.columns),
        "data": json.loads(df.head(limite).to_json(orient="records", date_format="iso"))
    }


@router.get("/query-riesgo")
def query_riesgo(
    fecha: date | None = Query(None, description=DESC_FECHA),
    limite: int = Query(100, ge=1, description="Máximo de filas a mostrar"),
    ):
    """Devuelve solo el resultado de la query de Riesgos (df_riesgo_val)"""
    try:
        return _resumen_query(consultar_riesgo_val(fecha), limite)

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/query-negocio")
def query_negocio(
    fecha: date | None = Query(None, description=DESC_FECHA),
    limite: int = Query(100, ge=1, description="Máximo de filas a mostrar"),
    ):
    """Devuelve solo el resultado de la query de Negocio (df_val_negocio)"""
    try:
        resultado = consultar_negocio_val(fecha)

        return {**_resumen_query(resultado, limite), "cod_meses": resultado["cod_meses"]}

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/query-snowflake")
def query_snowflake(
    fecha: date | None = Query(None, description=DESC_FECHA),
    limite: int = Query(100, ge=1, description="Máximo de filas a mostrar"),
    ):
    """Devuelve solo el resultado de la query de Snowflake (df_snowflake)"""
    try:
        return _resumen_query(consultar_snowflake_val(fecha), limite)

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


def _csv_response(df, nombre: str) -> Response:
    # Separador ';' y utf-8 con BOM para que Excel en español lo abra en columnas y con tildes
    return Response(
        content=df.to_csv(index=False, sep=";").encode("utf-8-sig"),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{nombre}"'}
    )


@router.get("/query-riesgo/csv")
def query_riesgo_csv(fecha: date | None = Query(None, description=DESC_FECHA)):
    """Descarga en CSV el resultado completo de la query de Riesgos"""
    try:
        resultado = consultar_riesgo_val(fecha)
        return _csv_response(resultado["df"], f"query_riesgo_{_sufijo(resultado)}.csv")

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/query-negocio/csv")
def query_negocio_csv(fecha: date | None = Query(None, description=DESC_FECHA)):
    """Descarga en CSV el resultado completo de la query de Negocio"""
    try:
        resultado = consultar_negocio_val(fecha)
        return _csv_response(resultado["df"], f"query_negocio_{_sufijo(resultado)}.csv")

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/query-snowflake/csv")
def query_snowflake_csv(fecha: date | None = Query(None, description=DESC_FECHA)):
    """Descarga en CSV el resultado completo de la query de Snowflake"""
    try:
        resultado = consultar_snowflake_val(fecha)
        return _csv_response(resultado["df"], f"query_snowflake_{_sufijo(resultado)}.csv")

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/excel")
def descargar_excel(fecha: date | None = Query(None, description=DESC_FECHA)):
    """Descarga el Excel que se adjunta en el correo, sin enviarlo"""
    try:
        resultado = generar_validacion(fecha)

        return Response(
            content=generar_excel(resultado),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{nombre_excel(resultado)}"'}
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/preview-correo", response_class=HTMLResponse)
def preview_correo(fecha: date | None = Query(None, description=DESC_FECHA)):
    """Muestra el correo tal como se enviaria, sin enviarlo"""
    try:
        asunto, html = armar_correo(generar_validacion(fecha))

        # El asunto se muestra como una barra arriba del correo (solo en la vista previa)
        barra = (f'<div style="padding:10px 16px;background:#262626;color:#fff;font:13px Segoe UI, Arial, sans-serif;">'
                 f'<b>Asunto:</b> {escape(asunto)}</div>')
        return re.sub(r"(<body[^>]*>)", lambda m: m.group(1) + barra, html, count=1)

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/ejecutar")
def ejecutar(fecha: date | None = Query(None, description=DESC_FECHA)):
    """Ejecuta el proceso y envia el correo"""
    try:
        return ejecutar_validacion(fecha)

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/enviar-prueba")
def enviar_correo_prueba(
    fecha: date | None = Query(None, description=DESC_FECHA),
    destinatarios: str | None = Query(None, description="Correos separados por coma. Por defecto, ALERTA_DESTINATARIOS"),
    ):
    """Envia el correo de la validacion con [PRUEBA] en el asunto, para ver como llega a la bandeja"""
    try:
        return enviar_prueba(fecha, destinatarios)

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
