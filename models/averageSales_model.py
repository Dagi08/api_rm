from pydantic import BaseModel
from typing import List


class Venta(BaseModel):
    periodo: str
    monto: float


class VentasRequest(BaseModel):
    ventas: List[Venta]