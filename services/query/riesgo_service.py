from db.database import get_connection
from services.query.query_builder import ejecutar_select


def consultar_riesgo(campos: list[str], tabla: str, condiciones: dict):
    return ejecutar_select(campos, tabla, condiciones, get_conn=get_connection)
