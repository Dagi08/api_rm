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


# Palabras que no pueden aparecer en una consulta libre (solo se permite leer)
PALABRAS_PROHIBIDAS = re.compile(
    r"\b(INSERT|UPDATE|DELETE|MERGE|TRUNCATE|DROP|ALTER|CREATE|INTO|EXEC|EXECUTE|"
    r"GRANT|REVOKE|DENY|DECLARE|SET|WAITFOR|BACKUP|RESTORE|SHUTDOWN|KILL|DBCC|USE|"
    r"BULK|OPENROWSET|OPENQUERY|OPENDATASOURCE)\b",
    re.IGNORECASE,
)


def validar_consulta_libre(consulta: str) -> str:
    """
    Valida lo que va despues del SELECT.
    Se revisa el texto completo, por eso tambien rechaza estas palabras dentro de un valor (ej: 'DROP')
    """
    consulta = consulta.strip()

    if not consulta:
        raise ValueError("La consulta está vacía")

    if ";" in consulta or "--" in consulta or "/*" in consulta:
        raise ValueError("La consulta no puede contener ';' ni comentarios")

    prohibida = PALABRAS_PROHIBIDAS.search(consulta)
    if prohibida:
        raise ValueError(f"Palabra no permitida en la consulta: {prohibida.group(0)}")

    return consulta


def ejecutar_select_libre(consulta: str, get_conn=get_connection) -> list[dict]:
    """
    El SELECT es fijo, el resto llega armado:
    SELECT {consulta}
    """

    query = f"SELECT {validar_consulta_libre(consulta)}"

    conn = get_conn()
    cursor = conn.cursor()

    try:
        cursor.execute(query)

        columns = [column[0] for column in cursor.description]
        rows = cursor.fetchall()
        result = [dict(zip(columns, row)) for row in rows]

        return result

    finally:
        cursor.close()
        conn.close()
