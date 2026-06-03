from scraper_mercadolibre import main as ejecutar_mercadolibre
from scraper_tiendas import main as ejecutar_otras_tiendas


def main():
    print("Iniciando scraping general...")

    try:
        ejecutar_mercadolibre()
    except Exception as e:
        print(f"Error en Mercado Libre: {e}")

    try:
        ejecutar_otras_tiendas()
    except Exception as e:
        print(f"Error en otras tiendas: {e}")

    print("Scraping finalizado.")


if __name__ == "__main__":
    main()