from fastapi import APIRouter, HTTPException
from models.averageSales_model import VentasRequest
from services.averageSales_service import calcular_promedios

router = APIRouter(
    prefix="/calculos",
    tags=["Calculos"]
)

@router.post("/average_sales")
def calcular_promedios_ventas(request: VentasRequest):

    try:
    
        # convertir lista a diccionario
        periodos = {
            v.periodo: v.monto
            for v in request.ventas
        }

        result = calcular_promedios(periodos)

        return {
            "success": True,
            "periodos_recibidos": len(request.ventas),
            "data": result
        }

    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
    
