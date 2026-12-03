import json
import re
from datetime import date, timedelta
from html import escape

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import HTMLResponse, Response
from services.alertas.validacion_service import (
    generar_validacion, armar_correo, generar_excel, nombre_excel, enviar_prueba
)

router = APIRouter(prefix="/validacion-rango", tags=["ALERTA VALIDACION (PRUEBA POR RANGO)"])

"""
Pruebas de la validacion con un rango de fechas libre, sin tocar el proceso semanal (/alertas/validacion).
fecha_inicio: por defecto, el lunes de esta semana
fecha_fin: por defecto, hoy (incluido)
"""

DESC_INICIO = "Fecha inicial (YYYY-MM-DD). Por defecto, el lunes de esta semana"
DESC_FIN = "Fecha final, incluida (YYYY-MM-DD). Por defecto, hoy"


def _rango(fecha_inicio: date | None, fecha_fin: date | None) -> tuple[date, date]:
    hoy = date.today()
    inicio = fecha_inicio or (hoy - timedelta(days=hoy.weekday()))
    fin = fecha_fin or hoy

    if inicio > fin:
        raise HTTPException(status_code=400, detail=f"fecha_inicio ({inicio}) no puede ser mayor que fecha_fin ({fin})")

    return inicio, fin


@router.get("/preview")
def preview(
    fecha_inicio: date | None = Query(None, description=DESC_INICIO),
    fecha_fin: date | None = Query(None, description=DESC_FIN),
    ):
    """Ejecuta la validacion en el rango y devuelve el resumen y el df_final_val, sin enviar correo"""
    rango = _rango(fecha_inicio, fecha_fin)

    try:
        resultado = generar_validacion(rango=rango)
        df_final_val = resultado["df_final_val"]

        return {
            "success": True,
            "fecha_inicio": resultado["fecha_inicio"].isoformat(),
            "fecha_fin": resultado["fecha_fin"].isoformat(),
            "cod_meses": resultado["cod_meses"],
            "rows_riesgo": len(resultado["df_riesgo_val"]),
            "rows_negocio": len(resultado["df_val_negocio"]),
            "rows_final": len(df_final_val),
            "resumen_snowflake": resultado["comparacion"]["resumen"],
            "data": json.loads(df_final_val.to_json(orient="records", date_format="iso"))
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/excel")
def descargar_excel(
    fecha_inicio: date | None = Query(None, description=DESC_INICIO),
    fecha_fin: date | None = Query(None, description=DESC_FIN),
    ):
    """Descarga el Excel de la validacion del rango"""
    rango = _rango(fecha_inicio, fecha_fin)

    try:
        resultado = generar_validacion(rango=rango)

        return Response(
            content=generar_excel(resultado),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{nombre_excel(resultado)}"'}
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/preview-correo", response_class=HTMLResponse)
def preview_correo(
    fecha_inicio: date | None = Query(None, description=DESC_INICIO),
    fecha_fin: date | None = Query(None, description=DESC_FIN),
    ):
    """Muestra el correo de la validacion del rango, sin enviarlo"""
    rango = _rango(fecha_inicio, fecha_fin)

    try:
        asunto, html = armar_correo(generar_validacion(rango=rango))

        barra = (f'<div style="padding:10px 16px;background:#262626;color:#fff;font:13px Segoe UI, Arial, sans-serif;">'
                 f'<b>Asunto:</b> {escape(asunto)}</div>')
        return re.sub(r"(<body[^>]*>)", lambda m: m.group(1) + barra, html, count=1)

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/enviar-prueba")
def enviar_correo_prueba(
    fecha_inicio: date | None = Query(None, description=DESC_INICIO),
    fecha_fin: date | None = Query(None, description=DESC_FIN),
    destinatarios: str | None = Query(None, description="Correos separados por coma. Por defecto, ALERTA_DESTINATARIOS"),
    ):
    """Envia el correo de la validacion del rango con [PRUEBA] en el asunto"""
    rango = _rango(fecha_inicio, fecha_fin)

    try:
        return enviar_prueba(destinatarios=destinatarios, rango=rango)

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
