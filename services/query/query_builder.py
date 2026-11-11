import re
from db.database import get_connection

# Solo letras, numeros y guion bajo (evita inyeccion SQL en nombres de campos/tablas)
IDENTIFICADOR = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def validar_identificador(nombre: str) -> str:
    """
    Valida y escapa un nombre de campo o tabla.
    Permite esquema.tabla (ej: dbo.modelos) -> [dbo].[modelos]
    y base.esquema.tabla (ej: OtraBD.dbo.modelos) -> [OtraBD].[dbo].[modelos]
    para usar otra base de la misma instancia sin crear otra conexion
    """
    partes = nombre.strip().split(".")

    if len(partes) > 3 or not all(IDENTIFICADOR.match(p) for p in partes):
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


# Palabras que no pueden aparecer en un update libre (SET si se permite, el UPDATE ya es fijo)
PALABRAS_PROHIBIDAS_UPDATE = re.compile(
    r"\b(INSERT|UPDATE|DELETE|MERGE|TRUNCATE|DROP|ALTER|CREATE|INTO|EXEC|EXECUTE|"
    r"GRANT|REVOKE|DENY|DECLARE|WAITFOR|BACKUP|RESTORE|SHUTDOWN|KILL|DBCC|USE|"
    r"BULK|OPENROWSET|OPENQUERY|OPENDATASOURCE)\b",
    re.IGNORECASE,
)

# Forma obligatoria: {tabla} SET ... WHERE ...
# tabla puede ser: tabla, esquema.tabla o base.esquema.tabla (otra base de la misma instancia)
FORMA_UPDATE = re.compile(
    r"^([A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*){0,2})\s+SET\s+.+\s+WHERE\s+.+$",
    re.IGNORECASE | re.DOTALL,
)


def validar_update_libre(consulta: str) -> str:
    """
    Valida lo que va despues del UPDATE.
    Debe tener la forma: tabla SET ... WHERE ...  (el WHERE es obligatorio)
    Se revisa el texto completo, por eso tambien rechaza estas palabras dentro de un valor (ej: 'DROP')
    """
    consulta = consulta.strip()

    if not consulta:
        raise ValueError("La consulta está vacía")

    if ";" in consulta or "--" in consulta or "/*" in consulta:
        raise ValueError("La consulta no puede contener ';' ni comentarios")

    prohibida = PALABRAS_PROHIBIDAS_UPDATE.search(consulta)
    if prohibida:
        raise ValueError(f"Palabra no permitida en la consulta: {prohibida.group(0)}")

    if not FORMA_UPDATE.match(consulta):
        raise ValueError("La consulta debe tener la forma: tabla SET campo = valor WHERE condicion")

    return consulta


# Palabras que no pueden aparecer en un insert libre (el INSERT INTO ya es fijo, solo se permite VALUES)
PALABRAS_PROHIBIDAS_INSERT = re.compile(
    r"\b(INSERT|UPDATE|DELETE|MERGE|TRUNCATE|DROP|ALTER|CREATE|INTO|EXEC|EXECUTE|SELECT|"
    r"GRANT|REVOKE|DENY|DECLARE|SET|WAITFOR|BACKUP|RESTORE|SHUTDOWN|KILL|DBCC|USE|"
    r"BULK|OPENROWSET|OPENQUERY|OPENDATASOURCE)\b",
    re.IGNORECASE,
)

# Forma obligatoria: {tabla} (campo1, campo2, ...) VALUES (...)
# tabla puede ser: tabla, esquema.tabla o base.esquema.tabla (otra base de la misma instancia)
FORMA_INSERT = re.compile(
    r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*){0,2}\s*"
    r"\(\s*[A-Za-z_][A-Za-z0-9_]*(\s*,\s*[A-Za-z_][A-Za-z0-9_]*)*\s*\)\s*"
    r"VALUES\s*\(.+\)$",
    re.IGNORECASE | re.DOTALL,
)


def validar_insert_libre(consulta: str) -> str:
    """
    Valida lo que va despues del INSERT INTO.
    Debe tener la forma: tabla (campo1, campo2) VALUES (valor1, valor2)
    Los campos son obligatorios. Se revisa el texto completo, por eso tambien rechaza estas palabras dentro de un valor
    """
    consulta = consulta.strip()

    if not consulta:
        raise ValueError("La consulta está vacía")

    if ";" in consulta or "--" in consulta or "/*" in consulta:
        raise ValueError("La consulta no puede contener ';' ni comentarios")

    prohibida = PALABRAS_PROHIBIDAS_INSERT.search(consulta)
    if prohibida:
        raise ValueError(f"Palabra no permitida en la consulta: {prohibida.group(0)}")

    if not FORMA_INSERT.match(consulta):
        raise ValueError("La consulta debe tener la forma: tabla (campo1, campo2) VALUES (valor1, valor2)")

    return consulta


def ejecutar_insert_libre(consulta: str, get_conn=get_connection) -> int:
    """
    El INSERT INTO es fijo, el resto llega armado:
    INSERT INTO {consulta}
    Devuelve la cantidad de filas insertadas.
    """

    query = f"INSERT INTO {validar_insert_libre(consulta)}"

    conn = get_conn()
    cursor = conn.cursor()

    try:
        cursor.execute(query)
        filas = cursor.rowcount
        conn.commit()

        return filas

    except Exception:
        conn.rollback()
        raise

    finally:
        cursor.close()
        conn.close()


def ejecutar_update_libre(consulta: str, get_conn=get_connection) -> int:
    """
    El UPDATE es fijo, el resto llega armado:
    UPDATE {consulta}
    Devuelve la cantidad de filas actualizadas.
    """

    query = f"UPDATE {validar_update_libre(consulta)}"

    conn = get_conn()
    cursor = conn.cursor()

    try:
        cursor.execute(query)
        filas = cursor.rowcount
        conn.commit()

        return filas

    except Exception:
        conn.rollback()
        raise

    finally:
        cursor.close()
        conn.close()
