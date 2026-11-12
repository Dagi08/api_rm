import snowflake.connector
from cryptography.hazmat.primitives import serialization
from core.config import settings


def _cargar_llave_privada() -> bytes:
    """
    Lee la llave RSA (.p8 / .pem) desde SF_PRIVATE_KEY_PATH
    y la devuelve en formato DER, que es lo que pide el conector
    """
    if not settings.SF_PRIVATE_KEY_PATH:
        raise Exception("No está definido SF_PRIVATE_KEY_PATH en el .env")

    passphrase = settings.SF_PRIVATE_KEY_PASSPHRASE.encode() if settings.SF_PRIVATE_KEY_PASSPHRASE else None

    with open(settings.SF_PRIVATE_KEY_PATH, "rb") as f:
        llave = serialization.load_pem_private_key(f.read(), password=passphrase)

    return llave.private_bytes(
        encoding=serialization.Encoding.DER,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )


def get_connection_snowflake():
    return snowflake.connector.connect(
        account=settings.SF_ACCOUNT,
        user=settings.SF_USER,
        private_key=_cargar_llave_privada(),
        warehouse=settings.SF_WAREHOUSE,
        database=settings.SF_DATABASE,
        schema=settings.SF_SCHEMA,
        role=settings.SF_ROLE,
    )


if __name__ == "__main__":
    # Prueba de conexion:
    # uv run python -m db.database_snowflake
    conn = get_connection_snowflake()
    cursor = conn.cursor()

    try:
        cursor.execute("select current_user(), current_role(), current_warehouse(), current_database(), current_schema()")
        print(dict(zip(["user", "role", "warehouse", "database", "schema"], cursor.fetchone())))

    finally:
        cursor.close()
        conn.close()
