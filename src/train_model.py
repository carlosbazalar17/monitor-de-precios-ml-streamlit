import os
import re
import joblib
import numpy as np
import pandas as pd

from database import get_connection

from sklearn.model_selection import train_test_split
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score


BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
MODEL_PATH = os.path.join(BASE_DIR, "models", "modelo_precio.pkl")
METRICS_PATH = os.path.join(BASE_DIR, "models", "metricas_modelo.txt")


def cargar_datos():
    conn = get_connection()

    query = """
        SELECT 
            p.id_producto,
            p.nombre,
            p.tienda,
            p.categoria,
            p.marca,
            h.precio,
            h.fecha_extraccion
        FROM historial_precios h
        INNER JOIN productos p
            ON h.id_producto = p.id_producto
    """

    df = pd.read_sql(query, conn)
    conn.close()

    return df


def obtener_ultimo_precio(df):
    df["fecha_extraccion"] = pd.to_datetime(df["fecha_extraccion"])

    df_ultimo = (
        df.sort_values("fecha_extraccion")
        .groupby("id_producto", as_index=False)
        .tail(1)
        .copy()
    )

    return df_ultimo


def limpiar_texto(texto):
    if pd.isna(texto):
        return ""

    texto = str(texto).lower()
    texto = re.sub(r"[^a-záéíóúñ0-9 ]", " ", texto)
    texto = re.sub(r"\s+", " ", texto).strip()

    return texto


def crear_features(df):
    df = df.copy()

    df["nombre_limpio"] = df["nombre"].apply(limpiar_texto)

    df["tienda"] = df["tienda"].fillna("No especificado")
    df["categoria"] = df["categoria"].fillna("No especificado")
    df["marca"] = df["marca"].fillna("No identificada")

    df["longitud_nombre"] = df["nombre_limpio"].apply(len)
    df["cantidad_palabras"] = df["nombre_limpio"].apply(lambda x: len(x.split()))

    palabras_clave = [
        "gamer", "gaming", "laptop", "monitor", "mouse",
        "teclado", "bluetooth", "inalambrico", "ssd",
        "ram", "intel", "amd", "ryzen", "core", "i5",
        "i7", "i9", "led", "curvo", "full", "hd"
    ]

    for palabra in palabras_clave:
        nombre_columna = f"tiene_{palabra}"
        df[nombre_columna] = df["nombre_limpio"].apply(
            lambda x: 1 if palabra in x else 0
        )

    return df


def clasificar_recomendacion(precio_actual, precio_estimado):
    if precio_estimado <= 0:
        return "PRECIO NORMAL"

    diferencia = ((precio_estimado - precio_actual) / precio_estimado) * 100

    if diferencia >= 15:
        return "BUENA OFERTA"
    elif diferencia <= -15:
        return "PRECIO ALTO"
    else:
        return "PRECIO NORMAL"


def guardar_predicciones_sql(df_pred):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("DELETE FROM predicciones_productos;")

    for _, row in df_pred.iterrows():
        cursor.execute("""
            INSERT INTO predicciones_productos (
                id_producto,
                precio_actual,
                precio_estimado,
                diferencia_porcentual,
                recomendacion
            )
            VALUES (?, ?, ?, ?, ?)
        """,
        int(row["id_producto"]),
        float(row["precio_actual"]),
        float(row["precio_estimado"]),
        float(row["diferencia_porcentual"]),
        str(row["recomendacion"])
        )

    conn.commit()
    conn.close()


def entrenar_modelo():
    print("Cargando datos desde SQL Server...")

    df = cargar_datos()

    if df.empty:
        print("No hay datos para entrenar el modelo.")
        return

    df = obtener_ultimo_precio(df)
    df = crear_features(df)

    df = df.dropna(subset=["precio"])
    df = df[df["precio"] > 0]

    print(f"Productos disponibles para entrenamiento: {len(df)}")

    if len(df) < 30:
        print("Hay pocos datos para entrenar. Ejecuta más scrapers antes de entrenar.")
        return

    columnas_categoricas = [
        "tienda",
        "categoria",
        "marca"
    ]

    columnas_texto = "nombre_limpio"

    columnas_numericas = [
        "longitud_nombre",
        "cantidad_palabras",
        "tiene_gamer",
        "tiene_gaming",
        "tiene_laptop",
        "tiene_monitor",
        "tiene_mouse",
        "tiene_teclado",
        "tiene_bluetooth",
        "tiene_inalambrico",
        "tiene_ssd",
        "tiene_ram",
        "tiene_intel",
        "tiene_amd",
        "tiene_ryzen",
        "tiene_core",
        "tiene_i5",
        "tiene_i7",
        "tiene_i9",
        "tiene_led",
        "tiene_curvo",
        "tiene_full",
        "tiene_hd"
    ]

    X = df[
        columnas_categoricas +
        [columnas_texto] +
        columnas_numericas
    ]

    y = df["precio"]

    preprocesador = ColumnTransformer(
        transformers=[
            (
                "categoricas",
                OneHotEncoder(handle_unknown="ignore"),
                columnas_categoricas
            ),
            (
                "texto",
                TfidfVectorizer(max_features=500, ngram_range=(1, 2)),
                columnas_texto
            ),
            (
                "numericas",
                StandardScaler(),
                columnas_numericas
            )
        ]
    )

    modelo = RandomForestRegressor(
        n_estimators=300,
        random_state=42,
        max_depth=15,
        min_samples_split=3,
        min_samples_leaf=2,
        n_jobs=-1
    )

    pipeline = Pipeline(
        steps=[
            ("preprocesador", preprocesador),
            ("modelo", modelo)
        ]
    )

    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=0.25,
        random_state=42
    )

    print("Entrenando modelo Random Forest...")

    pipeline.fit(X_train, y_train)

    y_pred = pipeline.predict(X_test)

    mae = mean_absolute_error(y_test, y_pred)
    rmse = np.sqrt(mean_squared_error(y_test, y_pred))
    r2 = r2_score(y_test, y_pred)

    print("\nEvaluación del modelo")
    print(f"MAE : S/ {mae:.2f}")
    print(f"RMSE: S/ {rmse:.2f}")
    print(f"R2  : {r2:.4f}")

    os.makedirs(os.path.dirname(MODEL_PATH), exist_ok=True)

    joblib.dump(pipeline, MODEL_PATH)

    with open(METRICS_PATH, "w", encoding="utf-8") as file:
        file.write("Evaluación del modelo predictivo de precios\n")
        file.write("==========================================\n\n")
        file.write(f"Total productos usados: {len(df)}\n")
        file.write(f"Modelo: RandomForestRegressor\n")
        file.write(f"MAE: S/ {mae:.2f}\n")
        file.write(f"RMSE: S/ {rmse:.2f}\n")
        file.write(f"R2: {r2:.4f}\n\n")
        file.write("Interpretación:\n")
        file.write(
            "El modelo estima el precio esperado de un producto tecnológico "
            "a partir de su tienda, categoría, marca y características textuales "
            "extraídas del nombre del producto. Luego, el sistema compara el precio "
            "real contra el precio estimado para clasificar la conveniencia de compra.\n"
        )

    print(f"\nModelo guardado en: {MODEL_PATH}")
    print(f"Métricas guardadas en: {METRICS_PATH}")

    print("\nGenerando predicciones para todos los productos...")

    df["precio_estimado"] = pipeline.predict(X)

    df["diferencia_porcentual"] = (
        (df["precio_estimado"] - df["precio"]) / df["precio_estimado"]
    ) * 100

    df["recomendacion"] = df.apply(
        lambda row: clasificar_recomendacion(
            row["precio"],
            row["precio_estimado"]
        ),
        axis=1
    )

    df_pred = df[
        [
            "id_producto",
            "precio",
            "precio_estimado",
            "diferencia_porcentual",
            "recomendacion"
        ]
    ].copy()

    df_pred = df_pred.rename(
        columns={
            "precio": "precio_actual"
        }
    )

    guardar_predicciones_sql(df_pred)

    print("Predicciones guardadas correctamente en SQL Server.")

    resumen = df_pred["recomendacion"].value_counts()

    print("\nResumen de recomendaciones:")
    print(resumen)


if __name__ == "__main__":
    entrenar_modelo()