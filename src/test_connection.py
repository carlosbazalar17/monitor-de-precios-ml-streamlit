from database import get_connection

try:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT DB_NAME()")
    db_name = cursor.fetchone()[0]

    print("Conexión exitosa a SQL Server")
    print(f"Base de datos actual: {db_name}")

    conn.close()

except Exception as e:
    print("Error al conectar con SQL Server:")
    print(e)