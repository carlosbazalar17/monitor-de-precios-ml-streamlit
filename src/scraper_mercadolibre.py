import re
import time
from storage import guardar_productos

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options


MARCAS = [
    "lenovo", "hp", "asus", "acer", "dell", "apple", "msi",
    "samsung", "lg", "huawei", "xiaomi", "redmi", "honor",
    "logitech", "sony", "philips", "kingston", "hyperx"
]


def limpiar_precio(texto):
    if not texto:
        return None

    texto = texto.replace(".", "").replace(",", ".")
    precio = re.sub(r"[^0-9.]", "", texto)

    if precio == "":
        return None

    return float(precio)


def detectar_marca(nombre):
    nombre_lower = nombre.lower()

    for marca in MARCAS:
        if marca in nombre_lower:
            return marca.upper()

    return "No identificada"


def iniciar_driver():
    options = Options()

    # Primero lo dejamos visible para verificar que cargue bien.
    # Cuando funcione, puedes activar headless.
    # options.add_argument("--headless=new")

    options.add_argument("--window-size=1920,1080")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")

    driver = webdriver.Chrome(options=options)
    return driver


def construir_url_busqueda(query, pagina):
    query_url = query.strip().lower().replace(" ", "-")

    if pagina == 1:
        return f"https://listado.mercadolibre.com.pe/{query_url}"

    desde = ((pagina - 1) * 48) + 1
    return f"https://listado.mercadolibre.com.pe/{query_url}_Desde_{desde}_NoIndex_True"


def extraer_productos(query="laptop", categoria="Laptops", paginas=1):
    productos = []
    driver = iniciar_driver()

    for pagina in range(1, paginas + 1):
        url = construir_url_busqueda(query, pagina)
        print(f"Extrayendo Mercado Libre con Selenium: {url}")

        driver.get(url)
        time.sleep(6)

        # Hacer scroll para cargar más contenido
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight / 2);")
        time.sleep(2)

        cards = driver.find_elements(By.CSS_SELECTOR, "li.ui-search-layout__item")

        if not cards:
            cards = driver.find_elements(By.CSS_SELECTOR, "div.poly-card")

        if not cards:
            cards = driver.find_elements(By.CSS_SELECTOR, "div.ui-search-result__wrapper")

        print(f"Productos encontrados: {len(cards)}")

        for card in cards:
            try:
                nombre = None
                precio = None
                url_producto = None

                # Título y URL
                posibles_titulos = card.find_elements(
                    By.CSS_SELECTOR,
                    "a.poly-component__title, "
                    "h2.poly-component__title, "
                    "h2.ui-search-item__title, "
                    "a.ui-search-link"
                )

                for elemento in posibles_titulos:
                    texto = elemento.text.strip()
                    href = elemento.get_attribute("href")

                    if texto and len(texto) > 5:
                        nombre = texto

                    if href and "mercadolibre" in href:
                        url_producto = href

                    if nombre and url_producto:
                        break

                # Precio
                posibles_precios = card.find_elements(
                    By.CSS_SELECTOR,
                    "span.andes-money-amount__fraction, "
                    ".price-tag-fraction"
                )

                for elemento in posibles_precios:
                    texto_precio = elemento.text.strip()
                    precio = limpiar_precio(texto_precio)

                    if precio is not None:
                        break

                if not nombre or precio is None or not url_producto:
                    continue

                producto = {
                    "nombre": nombre,
                    "tienda": "Mercado Libre",
                    "categoria": categoria,
                    "marca": detectar_marca(nombre),
                    "precio": precio,
                    "moneda": "PEN",
                    "disponibilidad": "No especificado",
                    "url": url_producto
                }

                productos.append(producto)

            except Exception as e:
                print(f"Producto omitido por error: {e}")

        time.sleep(2)

    driver.quit()
    return productos


def main():
    productos = []

    busquedas = [
        ("laptop", "Laptops"),
        ("monitor", "Monitores"),
        ("mouse gamer", "Mouse"),
        ("teclado gamer", "Teclados"),
        ("audifonos bluetooth", "Audífonos")
    ]

    for query, categoria in busquedas:
        productos_categoria = extraer_productos(
            query=query,
            categoria=categoria,
            paginas=1
        )

        productos.extend(productos_categoria)

    print(f"Total productos extraídos de Mercado Libre: {len(productos)}")

    guardar_productos(productos)


if __name__ == "__main__":
    main()