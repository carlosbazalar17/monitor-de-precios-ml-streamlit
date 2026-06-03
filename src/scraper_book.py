import re
import requests
from bs4 import BeautifulSoup
from database import get_connection

BASE_URL = "https://books.toscrape.com/catalogue/page-{}.html"
MAIN_URL = "https://books.toscrape.com/catalogue/"


def limpiar_precio(precio_texto):
    precio_limpio = re.sub(r"[^0-9.]", "", precio_texto)
    return float(precio_limpio)


def extraer_productos(paginas=5):
    productos = []

    for pagina in range(1, paginas + 1):
        url = BASE_URL.format(pagina)

        response = requests.get(url, timeout=10)
        response.encoding = "utf-8"

        if response.status_code != 200:
            print(f"No se pudo acceder a la página {pagina}")
            continue

        soup = BeautifulSoup(response.text, "html.parser")
        articulos = soup.select("article.product_pod")

        for articulo in articulos:
            titulo = articulo.select_one("h3 a")["title"]
            precio = limpiar_precio(articulo.select_one(".price_color").text)
            disponibilidad = articulo.select_one(".availability").text.strip()
            rating = articulo.select_one("p.star-rating")["class"][1]

            url_relativa = articulo.select_one("h3 a")["href"]
            url_producto = MAIN_URL + url_relativa

            productos.append({
                "titulo": titulo,
                "categoria": "Libros",
                "precio": precio,
                "disponibilidad": disponibilidad,
                "rating": rating,
                "url": url_producto
            })

    return productos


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
        INSERT INTO productos (titulo, categoria, rating, url)
        OUTPUT INSERTED.id_producto
        VALUES (?, ?, ?, ?)
    """,
    producto["titulo"],
    producto["categoria"],
    producto["rating"],
    producto["url"]
    )

    return cursor.fetchone()[0]


def guardar_historial(productos):
    conn = get_connection()
    cursor = conn.cursor()

    for producto in productos:
        id_producto = obtener_o_crear_producto(cursor, producto)

        cursor.execute("""
            INSERT INTO historial_precios (
                id_producto,
                precio,
                disponibilidad
            )
            VALUES (?, ?, ?)
        """,
        id_producto,
        producto["precio"],
        producto["disponibilidad"]
        )

    conn.commit()
    conn.close()


def main():
    productos = extraer_productos(paginas=5)

    print(f"Productos extraídos: {len(productos)}")

    guardar_historial(productos)

    print("Historial de precios guardado correctamente en SQL Server")


if __name__ == "__main__":
    main()
    
    