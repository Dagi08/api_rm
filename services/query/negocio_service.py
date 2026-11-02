from db.database_negocio import get_connection_negocio
from services.query.query_builder import ejecutar_select


def consultar_negocio(campos: list[str], tabla: str, condiciones: dict):
    return ejecutar_select(campos, tabla, condiciones, get_conn=get_connection_negocio)
