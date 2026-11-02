from fastapi import APIRouter, HTTPException
from models.query.negocio_model import QueryNegocioRequest
from services.query.negocio_service import consultar_negocio

router = APIRouter(prefix="/negocio", tags=["QUERY NEGOCIO"])

"""
Consulta dinamica sobre la base de Negocio:
SELECT {campos} FROM {tabla} WHERE {condicion1} AND {condicion2} ...

"""

@router.post("/")
def consultar(request: QueryNegocioRequest):
    try:
        result = consultar_negocio(request.campos, request.tabla, request.condiciones)

        return {
            "success": True,
            "rows": len(result),
            "data": result
        }

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
