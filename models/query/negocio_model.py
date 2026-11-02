from pydantic import BaseModel, Field
from typing import List, Dict


class QueryNegocioRequest(BaseModel):
    campos: List[str] = Field(..., min_length=1, description="Campos del SELECT")
    tabla: str = Field(..., description="Tabla a consultar (ej: clientes o dbo.clientes)")
    condiciones: Dict[str, str | int | float] = Field(..., min_length=1, description="Condiciones del WHERE (campo: valor), unidas con AND")
