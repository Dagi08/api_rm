from fastapi import APIRouter, HTTPException
from models.query.riesgo_model import QueryRiesgoRequest, QueryRiesgoLibreRequest, UpdateRiesgoLibreRequest, InsertRiesgoLibreRequest
from services.query.riesgo_service import consultar_riesgo, consultar_riesgo_libre, actualizar_riesgo_libre, insertar_riesgo_libre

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


"""
Consulta libre sobre la base de Riesgo, el SELECT es fijo:
SELECT {query}

"""

@router.post("/ejecutar")
def ejecutar(request: QueryRiesgoLibreRequest):
    try:
        result = consultar_riesgo_libre(request.query)

        return {
            "success": True,
            "rows": len(result),
            "data": result
        }

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


"""
Actualizacion libre sobre la base de Riesgo, el UPDATE es fijo:
UPDATE {query}   (query = tabla SET ... WHERE ...)

"""

@router.post("/update")
def actualizar(request: UpdateRiesgoLibreRequest):
    try:
        filas = actualizar_riesgo_libre(request.query)

        return {
            "success": True,
            "rows_affected": filas
        }

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


"""
Insercion libre sobre la base de Riesgo, el INSERT INTO es fijo:
INSERT INTO {query}   (query = tabla (campo1, campo2) VALUES (valor1, valor2))

"""

@router.post("/insert")
def insertar(request: InsertRiesgoLibreRequest):
    try:
        filas = insertar_riesgo_libre(request.query)

        return {
            "success": True,
            "rows_affected": filas
        }

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
