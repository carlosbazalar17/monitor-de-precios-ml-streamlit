import os
import sys
import pandas as pd
import streamlit as st
import plotly.express as px

# Permite importar database.py desde la carpeta src
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SRC_DIR = os.path.join(BASE_DIR, "src")
sys.path.append(SRC_DIR)

from database import get_connection


st.set_page_config(
    page_title="Monitor Inteligente de Precios",
    page_icon="📊",
    layout="wide"
)


def existe_tabla(nombre_tabla):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT COUNT(*)
        FROM INFORMATION_SCHEMA.TABLES
        WHERE TABLE_NAME = ?
    """, nombre_tabla)

    existe = cursor.fetchone()[0] > 0

    conn.close()
    return existe


@st.cache_data(ttl=300)
def cargar_datos():
    conn = get_connection()

    tiene_predicciones = existe_tabla("predicciones_productos")

    if tiene_predicciones:
        query = """
            SELECT
                p.id_producto,
                p.nombre,
                p.tienda,
                p.categoria,
                p.marca,
                p.url,
                h.precio,
                h.moneda,
                h.disponibilidad,
                h.fecha_extraccion,
                pr.precio_actual,
                pr.precio_estimado,
                pr.diferencia_porcentual,
                pr.recomendacion,
                pr.fecha_prediccion
            FROM historial_precios h
            INNER JOIN productos p
                ON h.id_producto = p.id_producto
            LEFT JOIN predicciones_productos pr
                ON p.id_producto = pr.id_producto
        """
    else:
        query = """
            SELECT
                p.id_producto,
                p.nombre,
                p.tienda,
                p.categoria,
                p.marca,
                p.url,
                h.precio,
                h.moneda,
                h.disponibilidad,
                h.fecha_extraccion
            FROM historial_precios h
            INNER JOIN productos p
                ON h.id_producto = p.id_producto
        """

    df = pd.read_sql(query, conn)
    conn.close()

    return df, tiene_predicciones


def obtener_ultimo_precio(df):
    df = df.copy()
    df["fecha_extraccion"] = pd.to_datetime(df["fecha_extraccion"])

    df_ultimo = (
        df.sort_values("fecha_extraccion")
        .groupby("id_producto", as_index=False)
        .tail(1)
        .copy()
    )

    return df_ultimo


st.title("📊 Monitor Inteligente de Precios")
st.write(
    "Sistema de web scraping, almacenamiento en SQL Server, análisis de precios "
    "y recomendaciones con machine learning."
)

if st.button("🔄 Actualizar datos del dashboard"):
    st.cache_data.clear()
    st.rerun()


try:
    df, tiene_predicciones = cargar_datos()
except Exception as e:
    st.error("Error al conectar o leer datos desde SQL Server.")
    st.exception(e)
    st.stop()


if df.empty:
    st.warning("No hay datos disponibles. Ejecuta primero los scrapers.")
    st.stop()


df["fecha_extraccion"] = pd.to_datetime(df["fecha_extraccion"])
df_ultimo = obtener_ultimo_precio(df)


# =========================
# SIDEBAR
# =========================

st.sidebar.header("Filtros")

tiendas = sorted(df_ultimo["tienda"].dropna().unique())
categorias = sorted(df_ultimo["categoria"].dropna().unique())
marcas = sorted(df_ultimo["marca"].dropna().unique())

tiendas_sel = st.sidebar.multiselect(
    "Tienda",
    options=tiendas,
    default=tiendas
)

categorias_sel = st.sidebar.multiselect(
    "Categoría",
    options=categorias,
    default=categorias
)

marcas_sel = st.sidebar.multiselect(
    "Marca",
    options=marcas,
    default=marcas
)

precio_min = float(df_ultimo["precio"].min())
precio_max = float(df_ultimo["precio"].max())

rango_precio = st.sidebar.slider(
    "Rango de precio",
    min_value=precio_min,
    max_value=precio_max,
    value=(precio_min, precio_max)
)

df_filtrado = df_ultimo[
    (df_ultimo["tienda"].isin(tiendas_sel)) &
    (df_ultimo["categoria"].isin(categorias_sel)) &
    (df_ultimo["marca"].isin(marcas_sel)) &
    (df_ultimo["precio"] >= rango_precio[0]) &
    (df_ultimo["precio"] <= rango_precio[1])
].copy()


if df_filtrado.empty:
    st.warning("No hay productos con los filtros seleccionados.")
    st.stop()


# =========================
# KPIs
# =========================

col1, col2, col3, col4 = st.columns(4)

col1.metric("Productos únicos", df_filtrado["id_producto"].nunique())
col2.metric("Tiendas", df_filtrado["tienda"].nunique())
col3.metric("Precio promedio", f"S/ {df_filtrado['precio'].mean():,.2f}")
col4.metric("Precio máximo", f"S/ {df_filtrado['precio'].max():,.2f}")

st.divider()


# =========================
# PREDICCIONES ML
# =========================

if tiene_predicciones and "recomendacion" in df_filtrado.columns:
    st.subheader("🤖 Recomendaciones del modelo predictivo")

    df_pred = df_filtrado.dropna(subset=["recomendacion"]).copy()

    if not df_pred.empty:
        col_a, col_b, col_c = st.columns(3)

        total_buenas = (df_pred["recomendacion"] == "BUENA OFERTA").sum()
        total_normales = (df_pred["recomendacion"] == "PRECIO NORMAL").sum()
        total_altas = (df_pred["recomendacion"] == "PRECIO ALTO").sum()

        col_a.metric("Buenas ofertas", total_buenas)
        col_b.metric("Precio normal", total_normales)
        col_c.metric("Precio alto", total_altas)

        df_resumen_ml = (
            df_pred.groupby("recomendacion", as_index=False)
            .agg(total=("id_producto", "nunique"))
        )

        fig_ml = px.pie(
            df_resumen_ml,
            names="recomendacion",
            values="total",
            title="Distribución de recomendaciones del modelo"
        )

        st.plotly_chart(fig_ml, use_container_width=True)

        st.subheader("🟢 Top productos recomendados como buena oferta")

        df_buenas = (
            df_pred[df_pred["recomendacion"] == "BUENA OFERTA"]
            .sort_values("diferencia_porcentual", ascending=False)
            .head(20)
        )

        if not df_buenas.empty:
            st.dataframe(
                df_buenas[
                    [
                        "nombre",
                        "tienda",
                        "categoria",
                        "marca",
                        "precio",
                        "precio_estimado",
                        "diferencia_porcentual",
                        "recomendacion",
                        "url"
                    ]
                ],
                use_container_width=True
            )
        else:
            st.info("Por ahora no hay productos clasificados como buena oferta.")
    else:
        st.info("La tabla de predicciones existe, pero todavía no tiene datos.")
else:
    st.info(
        "Todavía no hay predicciones ML cargadas. Cuando ejecutes `train_model.py`, "
        "aparecerán las recomendaciones aquí."
    )

st.divider()


# =========================
# TABLA GENERAL
# =========================

st.subheader("📦 Productos monitoreados")

columnas_tabla = [
    "nombre",
    "tienda",
    "categoria",
    "marca",
    "precio",
    "moneda",
    "fecha_extraccion",
    "url"
]

if tiene_predicciones and "recomendacion" in df_filtrado.columns:
    columnas_tabla = [
        "nombre",
        "tienda",
        "categoria",
        "marca",
        "precio",
        "precio_estimado",
        "diferencia_porcentual",
        "recomendacion",
        "fecha_extraccion",
        "url"
    ]

st.dataframe(
    df_filtrado[columnas_tabla],
    use_container_width=True
)


# =========================
# GRÁFICOS
# =========================

st.subheader("🏪 Productos por tienda")

df_tienda = (
    df_filtrado.groupby("tienda", as_index=False)
    .agg(total_productos=("id_producto", "nunique"))
    .sort_values("total_productos", ascending=False)
)

fig_tienda = px.bar(
    df_tienda,
    x="tienda",
    y="total_productos",
    text="total_productos",
    title="Cantidad de productos extraídos por tienda"
)

st.plotly_chart(fig_tienda, use_container_width=True)


st.subheader("🧩 Productos por categoría")

df_categoria = (
    df_filtrado.groupby("categoria", as_index=False)
    .agg(total_productos=("id_producto", "nunique"))
    .sort_values("total_productos", ascending=False)
)

fig_categoria = px.bar(
    df_categoria,
    x="categoria",
    y="total_productos",
    text="total_productos",
    title="Cantidad de productos por categoría"
)

st.plotly_chart(fig_categoria, use_container_width=True)


st.subheader("💰 Precio promedio por tienda y categoría")

df_precio_promedio = (
    df_filtrado.groupby(["tienda", "categoria"], as_index=False)
    .agg(precio_promedio=("precio", "mean"))
)

fig_precio = px.bar(
    df_precio_promedio,
    x="categoria",
    y="precio_promedio",
    color="tienda",
    barmode="group",
    title="Precio promedio por categoría y tienda"
)

st.plotly_chart(fig_precio, use_container_width=True)


st.subheader("📊 Distribución de precios")

fig_hist = px.histogram(
    df_filtrado,
    x="precio",
    nbins=30,
    title="Distribución general de precios"
)

st.plotly_chart(fig_hist, use_container_width=True)


# =========================
# TOP BARATOS Y CAROS
# =========================

col_izq, col_der = st.columns(2)

with col_izq:
    st.subheader("🟢 Top 15 productos más baratos")

    df_baratos = df_filtrado.sort_values("precio", ascending=True).head(15)

    st.dataframe(
        df_baratos[
            [
                "nombre",
                "tienda",
                "categoria",
                "marca",
                "precio",
                "url"
            ]
        ],
        use_container_width=True
    )

with col_der:
    st.subheader("🔴 Top 15 productos más caros")

    df_caros = df_filtrado.sort_values("precio", ascending=False).head(15)

    st.dataframe(
        df_caros[
            [
                "nombre",
                "tienda",
                "categoria",
                "marca",
                "precio",
                "url"
            ]
        ],
        use_container_width=True
    )


# =========================
# EVOLUCIÓN HISTÓRICA
# =========================

st.subheader("📈 Evolución histórica de precios")

productos_disponibles = df_filtrado["nombre"].sort_values().unique()

producto_sel = st.selectbox(
    "Selecciona un producto",
    options=productos_disponibles
)

id_producto_sel = (
    df_filtrado[df_filtrado["nombre"] == producto_sel]["id_producto"]
    .iloc[0]
)

df_historial_producto = (
    df[df["id_producto"] == id_producto_sel]
    .sort_values("fecha_extraccion")
)

fig_evolucion = px.line(
    df_historial_producto,
    x="fecha_extraccion",
    y="precio",
    markers=True,
    title=f"Evolución de precio: {producto_sel}"
)

st.plotly_chart(fig_evolucion, use_container_width=True)


st.caption(
    "Proyecto desarrollado con Python, Selenium, SQL Server, Streamlit, Plotly y Scikit-learn."
)