from db.database import get_connection

def ejecutar_sp_net(num_doc: str, tipo_doc: str):
    conn = get_connection()
    cursor = conn.cursor()

    try:
        cursor.execute(
            """
            EXEC dbo.sp_PruebaNet
                @Num_doc = ?,
                @Tipo_documento = ?
            """,
            (num_doc, tipo_doc)
        )

        columns = [column[0] for column in cursor.description]
        rows = cursor.fetchall()
        result = [dict(zip(columns, row)) for row in rows]

        return result

    finally:
        cursor.close()
        conn.close()
