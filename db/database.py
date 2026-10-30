import pyodbc
from core.config import settings

def get_connection():
    conn_parts = [
        f"DRIVER={{{settings.DB_DRIVER}}}",
        f"SERVER={settings.DB_HOST},{settings.DB_PORT}"
        if settings.DB_PORT else f"SERVER={settings.DB_HOST}",
        f"DATABASE={settings.DB_NAME}",
    ]

    if settings.DB_USER and settings.DB_PASSWORD:
        conn_parts.append(f"UID={settings.DB_USER}")
        conn_parts.append(f"PWD={settings.DB_PASSWORD}")
    else:
        conn_parts.append("Trusted_Connection=yes")

    if settings.DB_EXTRA_PARAMS:
        conn_parts.append(settings.DB_EXTRA_PARAMS)

    conn_str = ";".join(conn_parts)

    return pyodbc.connect(conn_str, timeout=5)
