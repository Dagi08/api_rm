from fastapi import APIRouter, HTTPException
from models.query.riesgo_model import QueryRiesgoRequest
from services.query.riesgo_service import consultar_riesgo

router = APIRouter(prefix="/riesgo", tags=["QUERY RIESGO"])

"""
Consulta dinamica:
SELECT {campos} FROM {tabla} WHERE {condicion1} AND {condicion2} ...

"""

@router.post("/")
def consultar(request: QueryRiesgoRequest):
    try:
        result = consultar_riesgo(request.campos, request.tabla, request.condiciones)

        return {
            "success": True,
            "rows": len(result),
            "data": result
        }

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
