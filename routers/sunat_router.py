from fastapi import APIRouter, HTTPException, Query
from services.sunat_service import consultar_sunat_pg

router = APIRouter(prefix="/sunat", tags=["SUNAT"])

@router.get("/", operation_id="consultar_sunat__get")
def consultar_fpg(ruc: str = Query(..., min_length=11, max_length=11), orden: str = Query(...),): # Verificacion de pagos RUC
    try:
        data = consultar_sunat_pg(ruc, orden)

        if not any(data.values()):
            raise HTTPException(status_code=404, detail="No se encontraron datos")

        return data

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    
@router.get("/cri", operation_id="") # Consulta RUC individual
def consultar_cri():
    try:
        data = ""
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    

@router.get("/crm", operation_id="") # Consulta RUC multiple
def consultar_crm():
    try:
        data = ""
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))