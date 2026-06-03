from database import get_connection


def obtener_o_crear_producto(cursor, producto):
    cursor.execute("""
        SELECT id_producto
        FROM productos
        WHERE url = ?
    """, producto["url"])

    resultado = cursor.fetchone()

    if resultado:
        return resultado[0]

    cursor.execute("""
        INSERT INTO productos (
            nombre,
            tienda,
            categoria,
            marca,
            url
        )
        OUTPUT INSERTED.id_producto
        VALUES (?, ?, ?, ?, ?)
    """,
    producto["nombre"],
    producto["tienda"],
    producto["categoria"],
    producto["marca"],
    producto["url"]
    )

    return cursor.fetchone()[0]


def guardar_productos(productos):
    if not productos:
        print("No hay productos para guardar.")
        return

    conn = get_connection()
    cursor = conn.cursor()

    for producto in productos:
        id_producto = obtener_o_crear_producto(cursor, producto)

        cursor.execute("""
            INSERT INTO historial_precios (
                id_producto,
                precio,
                moneda,
                disponibilidad
            )
            VALUES (?, ?, ?, ?)
        """,
        id_producto,
        producto["precio"],
        producto.get("moneda", "PEN"),
        producto.get("disponibilidad", "No especificado")
        )

    conn.commit()
    conn.close()

    print(f"{len(productos)} registros de historial guardados.")