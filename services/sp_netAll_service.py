from db.database import get_connection

def sp_netAll(num_ruc: str, tipo_doc: str):
    print(num_ruc)
    conn = get_connection()
    cursor = conn.cursor()

    try:
        cursor.execute(
            """
            EXEC dbo.sp_NetAll
                @Num_doc = ?,
                @Tipo_documento = ?
            """,
            (num_ruc, tipo_doc)
        )

        columns = [column[0] for column in cursor.description]
        rows = cursor.fetchall()
        result = [dict(zip(columns, row)) for row in rows]

        return result

    finally:
        cursor.close()
        conn.close()
