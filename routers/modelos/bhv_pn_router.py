from fastapi import APIRouter, HTTPException, Query
from services.modelos.bhv_pn_service import predecir_bhv_pn

router = APIRouter(prefix="/BHV_PN", tags=["MODELO BHV_PN"])

@router.get("/")
def consultar(documento: str = Query(..., description="Número de documento"), tipo_documento: str = Query(..., description="Tipo de documento")):
    try:
        return predecir_bhv_pn(documento, tipo_documento)

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
