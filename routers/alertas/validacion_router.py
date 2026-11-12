import json
from datetime import date

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import HTMLResponse, Response
from services.alertas.validacion_service import (
    generar_validacion, armar_correo, ejecutar_validacion, consultar_riesgo_val, consultar_negocio_val,
    consultar_snowflake_val, generar_excel, nombre_excel
)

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
            "resumen_snowflake": resultado["comparacion"]["resumen"],
            "data": json.loads(df_final_val.to_json(orient="records", date_format="iso"))
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


def _resumen_query(resultado: dict, limite: int) -> dict:
    df = resultado["df"]

    return {
        "success": True,
        "fecha": resultado["fecha"].isoformat(),
        "query": resultado["query"],
        "rows": len(df),
        "columnas": list(df.columns),
        "data": json.loads(df.head(limite).to_json(orient="records", date_format="iso"))
    }


@router.get("/query-riesgo")
def query_riesgo(
    fecha: date | None = Query(None, description="Fecha de creación (YYYY-MM-DD)"),
    limite: int = Query(100, ge=1, description="Máximo de filas a mostrar"),
    ):
    """Devuelve solo el resultado de la query de Riesgos (df_riesgo_val)"""
    try:
        return _resumen_query(consultar_riesgo_val(fecha), limite)

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/query-negocio")
def query_negocio(
    fecha: date | None = Query(None, description="Fecha de la que se toma el cod_mes (YYYY-MM-DD)"),
    limite: int = Query(100, ge=1, description="Máximo de filas a mostrar"),
    ):
    """Devuelve solo el resultado de la query de Negocio (df_val_negocio)"""
    try:
        resultado = consultar_negocio_val(fecha)

        return {**_resumen_query(resultado, limite), "cod_mes": resultado["cod_mes"]}

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/query-snowflake")
def query_snowflake(limite: int = Query(100, ge=1, description="Máximo de filas a mostrar")):
    """Devuelve solo el resultado de la query de Snowflake (semana actual)"""
    try:
        resultado = consultar_snowflake_val()
        df = resultado["df"]

        return {
            "success": True,
            "query": resultado["query"],
            "rows": len(df),
            "columnas": list(df.columns),
            "data": json.loads(df.head(limite).to_json(orient="records", date_format="iso"))
        }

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
def query_riesgo_csv(fecha: date | None = Query(None, description="Fecha de creación (YYYY-MM-DD)")):
    """Descarga en CSV el resultado completo de la query de Riesgos"""
    try:
        resultado = consultar_riesgo_val(fecha)
        return _csv_response(resultado["df"], f"query_riesgo_{resultado['fecha'].strftime('%Y%m%d')}.csv")

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/query-negocio/csv")
def query_negocio_csv(fecha: date | None = Query(None, description="Fecha de la que se toma el cod_mes (YYYY-MM-DD)")):
    """Descarga en CSV el resultado completo de la query de Negocio"""
    try:
        resultado = consultar_negocio_val(fecha)
        return _csv_response(resultado["df"], f"query_negocio_{resultado['cod_mes']}.csv")

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/query-snowflake/csv")
def query_snowflake_csv():
    """Descarga en CSV el resultado completo de la query de Snowflake"""
    try:
        resultado = consultar_snowflake_val()
        return _csv_response(resultado["df"], f"query_snowflake_{date.today().strftime('%Y%m%d')}.csv")

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/excel")
def descargar_excel(fecha: date | None = Query(None, description="Fecha de creación (YYYY-MM-DD)")):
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
