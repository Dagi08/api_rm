from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from services.modelos.scr_adm_pj_2024_service import predecir_scr_adm_pj_2024

router = APIRouter(prefix="/SCR_ADM_PJ_2024", tags=["MODELO SCR_ADM_PJ_2024"])

@router.get("/")
def consultar( avg_por_cuo_ini: float = Query(..., description="Porcentaje de cuota inicial, escala 0 a 100 (ej. 30 = 30%)"), ant_lab: float = Query(..., description="Antigüedad laboral en años (admite decimales)"), tip_mnd: Literal["PEN", "USD"] = Query(..., description="Tipo de moneda"), nom_zna: Literal["Sur", "Centro_Lima", "Selva_Norte"] = Query(..., description="Zona"), documento: str = Query(..., description="Número de documento"), tipo_documento: str = Query(..., description="Tipo de documento"), cod_mes: str = Query(..., description="Código de mes en formato YYYYMM o YYYY-MM"),):
    try:
        return predecir_scr_adm_pj_2024(avg_por_cuo_ini, ant_lab, tip_mnd, nom_zna, documento, tipo_documento, cod_mes)

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
