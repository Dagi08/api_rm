from db.database_negocio import get_connection_negocio
from services.query.query_builder import ejecutar_select, ejecutar_select_libre, ejecutar_update_libre, ejecutar_insert_libre


def consultar_negocio(campos: list[str], tabla: str, condiciones: dict):
    return ejecutar_select(campos, tabla, condiciones, get_conn=get_connection_negocio)


def consultar_negocio_libre(consulta: str):
    return ejecutar_select_libre(consulta, get_conn=get_connection_negocio)


def actualizar_negocio_libre(consulta: str) -> int:
    return ejecutar_update_libre(consulta, get_conn=get_connection_negocio)


def insertar_negocio_libre(consulta: str) -> int:
    return ejecutar_insert_libre(consulta, get_conn=get_connection_negocio)
