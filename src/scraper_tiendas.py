import os
import re
import time
from urllib.parse import quote_plus, urljoin

from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.options import Options

from storage import guardar_productos


MARCAS = [
    "lenovo", "hp", "asus", "acer", "dell", "apple", "msi",
    "samsung", "lg", "huawei", "xiaomi", "redmi", "honor",
    "logitech", "sony", "philips", "kingston", "hyperx",
    "intel", "amd", "nvidia", "gigabyte", "terabyte"
]


TIENDAS = {
    "Falabella": {
        "base_url": "https://www.falabella.com.pe",
        "search_url": "https://www.falabella.com.pe/falabella-pe/search?Ntt={query}",
        "card_selectors": [
            "[data-testid='pod']",
            ".pod",
            "div[id*='testId-pod']"
        ],
        "link_contains": [
            "/falabella-pe/product",
            "/product/"
        ]
    },
    "Ripley": {
        "base_url": "https://simple.ripley.com.pe",
        "search_url": "https://simple.ripley.com.pe/search/{query}",
        "card_selectors": [
            "[data-testid='product-item']",
            ".catalog-product-item",
            ".product-item",
            ".catalog-container__product"
        ],
        "link_contains": [
            "/p/",
            "/producto/"
        ]
    },
    "Hiraoka": {
        "base_url": "https://hiraoka.com.pe",
        "search_url": "https://hiraoka.com.pe/catalogsearch/result/?q={query}",
        "card_selectors": [
            ".product-item-info",
            ".product-item",
            "li.product-item"
        ],
        "link_contains": [
            ".html",
            "/producto/"
        ]
    }
}


def limpiar_precio(texto):
    if not texto:
        return None

    texto = str(texto)
    texto = texto.replace("S/", "")
    texto = texto.replace("s/", "")
    texto = texto.replace("PEN", "")
    texto = texto.strip()

    texto = re.sub(r"[^0-9,.]", "", texto)

    if not texto:
        return None

    # Caso: 2,699 o 2.699 como miles
    if "," in texto and "." not in texto:
        partes = texto.split(",")
        if len(partes[-1]) == 3:
            texto = texto.replace(",", "")
        else:
            texto = texto.replace(",", ".")

    elif "." in texto and "," not in texto:
        partes = texto.split(".")
        if len(partes[-1]) == 3:
            texto = texto.replace(".", "")

    elif "." in texto and "," in texto:
        ultima_coma = texto.rfind(",")
        ultimo_punto = texto.rfind(".")

        if ultima_coma > ultimo_punto:
            texto = texto.replace(".", "").replace(",", ".")
        else:
            texto = texto.replace(",", "")

    try:
        return float(texto)
    except ValueError:
        return None


def detectar_marca(nombre):
    nombre_lower = nombre.lower()

    for marca in MARCAS:
        if marca in nombre_lower:
            return marca.upper()

    return "No identificada"


def iniciar_driver():
    options = Options()

    # Déjalo visible al inicio para ver si carga bien.
    # Cuando todo funcione, puedes activar esta línea:
    # options.add_argument("--headless=new")

    options.add_argument("--window-size=1920,1080")
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-blink-features=AutomationControlled")

    driver = webdriver.Chrome(options=options)
    return driver


def hacer_scroll(driver):
    for i in range(3):
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(2)


def guardar_debug(tienda, query, driver):
    os.makedirs("data/debug", exist_ok=True)

    nombre_archivo = f"{tienda}_{query}".replace(" ", "_").lower()

    html_path = f"data/debug/{nombre_archivo}.html"
    png_path = f"data/debug/{nombre_archivo}.png"

    with open(html_path, "w", encoding="utf-8") as file:
        file.write(driver.page_source)

    driver.save_screenshot(png_path)

    print(f"Debug guardado en: {html_path}")
    print(f"Captura guardada en: {png_path}")


def extraer_precio_desde_texto(texto):
    patrones = [
        r"S/\s*[0-9][0-9.,]*",
        r"s/\s*[0-9][0-9.,]*",
        r"[0-9]{2,}[.,][0-9]{2}",
        r"[0-9]{3,}[.,]?[0-9]*"
    ]

    for patron in patrones:
        coincidencias = re.findall(patron, texto)

        for coincidencia in coincidencias:
            precio = limpiar_precio(coincidencia)

            if precio and precio > 10:
                return precio

    return None


def extraer_nombre_desde_texto(texto):
    lineas = [
        linea.strip()
        for linea in texto.split("\n")
        if linea.strip()
    ]

    palabras_omitidas = [
        "s/", "normal", "internet", "despacho", "retiro",
        "oferta", "antes", "precio", "agregar", "ver más",
        "cyber", "stock", "vendido"
    ]

    candidatas = []

    for linea in lineas:
        linea_lower = linea.lower()

        if len(linea) < 15:
            continue

        if any(palabra in linea_lower for palabra in palabras_omitidas):
            continue

        if re.search(r"^[0-9\s.,/]+$", linea_lower):
            continue

        candidatas.append(linea)

    if candidatas:
        return max(candidatas, key=len)

    return None


def obtener_url_producto(card, config):
    links = card.select("a[href]")

    for link in links:
        href = link.get("href")

        if not href:
            continue

        for fragmento in config["link_contains"]:
            if fragmento in href:
                return urljoin(config["base_url"], href)

    if links:
        return urljoin(config["base_url"], links[0].get("href"))

    return None


def extraer_cards(soup, config):
    cards = []

    for selector in config["card_selectors"]:
        encontrados = soup.select(selector)

        if encontrados:
            cards.extend(encontrados)

    # quitar duplicados visuales
    cards_unicos = []
    vistos = set()

    for card in cards:
        texto = card.get_text(" ", strip=True)

        if texto not in vistos:
            vistos.add(texto)
            cards_unicos.append(card)

    return cards_unicos


def extraer_productos_tienda(tienda, query, categoria):
    config = TIENDAS[tienda]
    query_url = quote_plus(query)

    url = config["search_url"].format(query=query_url)

    productos = []

    driver = iniciar_driver()

    print(f"\nExtrayendo {tienda}: {url}")

    driver.get(url)
    time.sleep(8)

    hacer_scroll(driver)

    soup = BeautifulSoup(driver.page_source, "html.parser")

    cards = extraer_cards(soup, config)

    print(f"Cards encontradas en {tienda}: {len(cards)}")

    if len(cards) == 0:
        guardar_debug(tienda, query, driver)
        driver.quit()
        return productos

    for card in cards:
        texto = card.get_text("\n", strip=True)

        nombre = extraer_nombre_desde_texto(texto)
        precio = extraer_precio_desde_texto(texto)
        url_producto = obtener_url_producto(card, config)

        if not nombre or not precio or not url_producto:
            continue

        producto = {
            "nombre": nombre[:500],
            "tienda": tienda,
            "categoria": categoria,
            "marca": detectar_marca(nombre),
            "precio": precio,
            "moneda": "PEN",
            "disponibilidad": "No especificado",
            "url": url_producto
        }

        productos.append(producto)

    driver.quit()

    print(f"Productos extraídos de {tienda}: {len(productos)}")

    return productos


def main():
    busquedas = [
        ("laptop", "Laptops"),
        ("monitor", "Monitores"),
        ("mouse gamer", "Mouse"),
        ("teclado gamer", "Teclados"),
        ("audifonos bluetooth", "Audífonos")
    ]

    tiendas = [
        "Falabella",
        "Ripley",
        "Hiraoka"
    ]

    todos_productos = []

    for tienda in tiendas:
        for query, categoria in busquedas:
            try:
                productos = extraer_productos_tienda(
                    tienda=tienda,
                    query=query,
                    categoria=categoria
                )

                todos_productos.extend(productos)

                time.sleep(3)

            except Exception as e:
                print(f"Error en {tienda} - {query}: {e}")

    print(f"\nTotal productos extraídos de otras tiendas: {len(todos_productos)}")

    guardar_productos(todos_productos)


if __name__ == "__main__":
    main()