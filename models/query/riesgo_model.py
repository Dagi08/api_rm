from pydantic import BaseModel, Field
from typing import List, Dict


class QueryRiesgoRequest(BaseModel):
    campos: List[str] = Field(..., min_length=1, description="Campos del SELECT")
    tabla: str = Field(..., description="Tabla a consultar (ej: modelos o dbo.modelos)")
    condiciones: Dict[str, str | int | float] = Field(..., min_length=1, description="Condiciones del WHERE (campo: valor), unidas con AND")


class QueryRiesgoLibreRequest(BaseModel):
    query: str = Field(..., min_length=1, description="Lo que va despues del SELECT (ej: * from dbo.modelos where id = 2)")


class UpdateRiesgoLibreRequest(BaseModel):
    query: str = Field(..., min_length=1, description="Lo que va despues del UPDATE (ej: dbo.modelos set estado = 'A' where id = 2)")


class InsertRiesgoLibreRequest(BaseModel):
    query: str = Field(..., min_length=1, description="Lo que va despues del INSERT INTO (ej: dbo.exc_scr (num_sol, periodo) values ('123', '2026-11-10'))")
