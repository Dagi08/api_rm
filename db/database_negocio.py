import pyodbc
from core.config import settings

def get_connection_negocio():
    conn_parts = [
        f"DRIVER={{{settings.NEG_DB_DRIVER}}}",
        f"SERVER={settings.NEG_DB_HOST},{settings.NEG_DB_PORT}"
        if settings.NEG_DB_PORT else f"SERVER={settings.NEG_DB_HOST}",
        f"DATABASE={settings.NEG_DB_NAME}",
    ]

    if settings.NEG_DB_USER and settings.NEG_DB_PASSWORD:
        conn_parts.append(f"UID={settings.NEG_DB_USER}")
        conn_parts.append(f"PWD={settings.NEG_DB_PASSWORD}")
    else:
        conn_parts.append("Trusted_Connection=yes")

    if settings.NEG_DB_EXTRA_PARAMS:
        conn_parts.append(settings.NEG_DB_EXTRA_PARAMS)

    conn_str = ";".join(conn_parts)

    return pyodbc.connect(conn_str, timeout=5)
