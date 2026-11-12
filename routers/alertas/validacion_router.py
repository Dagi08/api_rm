import json
from datetime import date

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import HTMLResponse
from services.alertas.validacion_service import generar_validacion, armar_correo, ejecutar_validacion

router = APIRouter(prefix="/validacion", tags=["ALERTA VALIDACION"])

"""
fecha: fecha de creacion de las solicitudes (YYYY-MM-DD). Si no se envia, toma el dia anterior.

"""

@router.get("/preview")
def preview(fecha: date | None = Query(None, description="Fecha de creación (YYYY-MM-DD)")):
    """Ejecuta las querys y devuelve el df_final_val, sin enviar correo"""
    try:
        resultado = generar_validacion(fecha)
        df_final_val = resultado["df_final_val"]

        return {
            "success": True,
            "fecha": resultado["fecha"].isoformat(),
            "cod_mes": resultado["cod_mes"],
            "rows_riesgo": len(resultado["df_riesgo_val"]),
            "rows_negocio": len(resultado["df_val_negocio"]),
            "rows_final": len(df_final_val),
            "data": json.loads(df_final_val.to_json(orient="records", date_format="iso"))
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/preview-querys")
def preview_querys(
    fecha: date | None = Query(None, description="Fecha de creación (YYYY-MM-DD)"),
    limite: int = Query(100, ge=1, description="Máximo de filas a mostrar por query"),
    ):
    """Devuelve el resultado de las 2 querys (df_riesgo_val y df_val_negocio), sin enviar correo"""
    try:
        resultado = generar_validacion(fecha)

        def _resumen(df):
            return {
                "rows": len(df),
                "columnas": list(df.columns),
                "data": json.loads(df.head(limite).to_json(orient="records", date_format="iso"))
            }

        return {
            "success": True,
            "fecha": resultado["fecha"].isoformat(),
            "cod_mes": resultado["cod_mes"],
            "df_riesgo_val": _resumen(resultado["df_riesgo_val"]),
            "df_val_negocio": _resumen(resultado["df_val_negocio"])
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/preview-correo", response_class=HTMLResponse)
def preview_correo(fecha: date | None = Query(None, description="Fecha de creación (YYYY-MM-DD)")):
    """Muestra el correo tal como se enviaria, sin enviarlo"""
    try:
        asunto, html = armar_correo(generar_validacion(fecha))

        return f"<h3>Asunto: {asunto}</h3><hr>{html}"

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/ejecutar")
def ejecutar(fecha: date | None = Query(None, description="Fecha de creación (YYYY-MM-DD)")):
    """Ejecuta el proceso y envia el correo"""
    try:
        return ejecutar_validacion(fecha)

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
