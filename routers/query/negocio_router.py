from fastapi import APIRouter, HTTPException
from models.query.negocio_model import QueryNegocioRequest, QueryNegocioLibreRequest, UpdateNegocioLibreRequest, InsertNegocioLibreRequest
from services.query.negocio_service import consultar_negocio, consultar_negocio_libre, actualizar_negocio_libre, insertar_negocio_libre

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


"""
Consulta libre sobre la base de Negocio, el SELECT es fijo:
SELECT {query}

"""

@router.post("/ejecutar")
def ejecutar(request: QueryNegocioLibreRequest):
    try:
        result = consultar_negocio_libre(request.query)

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
Actualizacion libre sobre la base de Negocio, el UPDATE es fijo:
UPDATE {query}   (query = tabla SET ... WHERE ...)

"""

@router.post("/update")
def actualizar(request: UpdateNegocioLibreRequest):
    try:
        filas = actualizar_negocio_libre(request.query)

        return {
            "success": True,
            "rows_affected": filas
        }

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


"""
Insercion libre sobre la base de Negocio, el INSERT INTO es fijo:
INSERT INTO {query}   (query = tabla (campo1, campo2) VALUES (valor1, valor2))

"""

@router.post("/insert")
def insertar(request: InsertNegocioLibreRequest):
    try:
        filas = insertar_negocio_libre(request.query)

        return {
            "success": True,
            "rows_affected": filas
        }

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
