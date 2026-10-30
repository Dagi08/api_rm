from fastapi import APIRouter, HTTPException, Query
from services.prediction_service import obtener_prediccion

router = APIRouter(prefix="/prediccion", tags=["PREDICCION"])

@router.get("/")
def consultar(cuota_inicial: str = Query(...), antiguedad_laboral: str = Query(...), tipo_moneda: str = Query(...), nombre_zona: str = Query(...), numero_documento: str = Query(...), tipo_documento: str = Query(...)):
    try:

        data = obtener_prediccion(
            cuota_inicial,
            antiguedad_laboral,
            tipo_moneda,
            nombre_zona,
            numero_documento,
            tipo_documento
        )

        return data

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))