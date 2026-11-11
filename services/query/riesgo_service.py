from db.database import get_connection
from services.query.query_builder import ejecutar_select, ejecutar_select_libre, ejecutar_update_libre, ejecutar_insert_libre


def consultar_riesgo(campos: list[str], tabla: str, condiciones: dict):
    return ejecutar_select(campos, tabla, condiciones, get_conn=get_connection)


def consultar_riesgo_libre(consulta: str):
    return ejecutar_select_libre(consulta, get_conn=get_connection)


def actualizar_riesgo_libre(consulta: str) -> int:
    return ejecutar_update_libre(consulta, get_conn=get_connection)


def insertar_riesgo_libre(consulta: str) -> int:
    return ejecutar_insert_libre(consulta, get_conn=get_connection)
