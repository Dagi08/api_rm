from fastapi import APIRouter, HTTPException, Query
from services.afp_service import AfpService

afp_service = AfpService()

router = APIRouter(prefix="/agentesw", tags=["AGENTE_SOWFLAKE"])

"""
Trae informacion si tiene afp
Campo opcional es el se segundo_nombre

"""

@router.post("/afp")
def consultar(
    tip_doc: str = Query(..., description = "Tipo de documento (DNI, CE, etc.)"), 
    num_doc: str = Query(..., description = "Número del documento"), 
    ape_pa: str = Query(..., description = "Apellido paterno"), 
    ape_ma: str = Query(..., description = "Apellido materno"), 
    primer_nom: str = Query(..., description = "Primer nombre"), 
    segundo_nom: str | None = Query(None, description = "Segundo nombre (Opcional)" ) 
    ):
    try:

        data = afp_service.consultar_afp(  tipo_doc = tip_doc
                                        , num_documento = num_doc
                                        , apellido_paterno = ape_pa
                                        , apellido_materno = ape_ma
                                        , primer_nombre = primer_nom
                                        , segundo_nombre = segundo_nom)
        return data

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))