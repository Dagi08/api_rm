from pydantic import BaseModel, Field
from typing import List, Dict


class QueryNegocioRequest(BaseModel):
    campos: List[str] = Field(..., min_length=1, description="Campos del SELECT")
    tabla: str = Field(..., description="Tabla a consultar (ej: clientes o dbo.clientes)")
    condiciones: Dict[str, str | int | float] = Field(..., min_length=1, description="Condiciones del WHERE (campo: valor), unidas con AND")


class QueryNegocioLibreRequest(BaseModel):
    query: str = Field(..., min_length=1, description="Lo que va despues del SELECT (ej: num_doc from negocio where doc = 2)")


class UpdateNegocioLibreRequest(BaseModel):
    query: str = Field(..., min_length=1, description="Lo que va despues del UPDATE (ej: dbo.clientes set estado = 'A' where num_doc = '12345678')")


class InsertNegocioLibreRequest(BaseModel):
    query: str = Field(..., min_length=1, description="Lo que va despues del INSERT INTO (ej: dbo.clientes (num_doc, estado) values ('12345678', 'A'))")
