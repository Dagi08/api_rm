import re
from db.database import get_connection

# Solo letras, numeros y guion bajo (evita inyeccion SQL en nombres de campos/tablas)
IDENTIFICADOR = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def validar_identificador(nombre: str) -> str:
    """
    Valida y escapa un nombre de campo o tabla.
    Permite esquema.tabla (ej: dbo.modelos) -> [dbo].[modelos]
    """
    partes = nombre.strip().split(".")

    if len(partes) > 2 or not all(IDENTIFICADOR.match(p) for p in partes):
        raise ValueError(f"Identificador no válido: {nombre}")

    return ".".join(f"[{p}]" for p in partes)


def ejecutar_select(campos: list[str], tabla: str, condiciones: dict, get_conn=get_connection) -> list[dict]:
    """
    Flujo comun para todas las consultas:
    SELECT {campos} FROM {tabla} WHERE {condicion1} AND {condicion2} ...
    get_conn: funcion que devuelve la conexion a usar (riesgo, negocio, ...)
    """

    select = ", ".join(validar_identificador(c) for c in campos)
    tabla_sql = validar_identificador(tabla)

    # -------- WHERE (siempre con AND, valores parametrizados) --------
    where = " AND ".join(f"{validar_identificador(c)} = ?" for c in condiciones)
    valores = tuple(condiciones.values())

    query = f"SELECT {select} FROM {tabla_sql} WHERE {where}"

    conn = get_conn()
    cursor = conn.cursor()

    try:
        cursor.execute(query, valores)

        columns = [column[0] for column in cursor.description]
        rows = cursor.fetchall()
        result = [dict(zip(columns, row)) for row in rows]

        return result

    finally:
        cursor.close()
        conn.close()
