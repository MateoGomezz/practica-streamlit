import pandas as pd
import numpy as np
import plotly.express as px
import streamlit as st
import os
import zipfile
import shutil


px.defaults.template = "plotly_white"

#Aquí definimos la configuración general de la página

st.set_page_config(
    page_title="Dashboard Ventas - Práctica Streamlit Mateo",
    page_icon="📈",
    layout="wide",
) #esto no permite definir el título del navegador, el icono y usamos wide que nos permite aprovechar todo el ancho



#####################################################################

#Cargamos los datos
def ensure_csv_from_zip(zip_name: str, csv_name: str) -> None:
    # Si el CSV existe y tiene contenido, no hacemos nada
    if os.path.exists(csv_name) and os.path.getsize(csv_name) > 0:
        return

    # Si existe pero está vacío, lo borramos para regenerarlo bien
    if os.path.exists(csv_name) and os.path.getsize(csv_name) == 0:
        os.remove(csv_name)

    if not os.path.exists(zip_name):
        return

    with zipfile.ZipFile(zip_name, "r") as z:
        # buscamos el CSV "más grande" dentro del zip (por si hay varios)
        csv_members = [m for m in z.infolist() if m.filename.lower().endswith(".csv") and m.file_size > 0]
        if not csv_members:
            return

        best = max(csv_members, key=lambda x: x.file_size)  # el más grande = el dataset real

        # extraemos a un path temporal y luego copiamos como csv_name en raíz
        extracted_path = z.extract(best.filename, ".")
        with open(extracted_path, "rb") as src, open(csv_name, "wb") as dst:
            shutil.copyfileobj(src, dst)

#@st.cache_data #sirve para que streamlit no lea de nuevo los csv cada vez que movemos algún filtro en la página (ganamos en velocidad)
def load_data():
   
   
    ensure_csv_from_zip("parte_1.zip", "parte_1.csv")
    ensure_csv_from_zip("parte_2.zip", "parte_2.csv")
        
    df1 = pd.read_csv("parte_1.csv", low_memory=False)
    df2 = pd.read_csv("parte_2.csv", low_memory=False)
    df = pd.concat([df1, df2], ignore_index=True)
    
    #Hemos usado pandas para cargar los archivos csv y los pega
    #uno encima de otro para crear un único dataframe. Usamos
    #ignore_index para reasignar correctamente los índices en el nuevo
    #dataframe grande.
    
    
    if "Unnamed: 0" in df.columns: #si aparece una columna "Unnamed 0" (que suele venir de un índice guardado por error) la borramos del dataframe
        df = df.drop(columns=["Unnamed: 0"]) #elimina la columna con ese nombre

    df["date"] = pd.to_datetime(df["date"], errors="coerce") #nos permite convertir los strings a fechas reales.
    
    
    df["store_nbr"] = pd.to_numeric(df["store_nbr"], errors="coerce").astype("Int64") #ponemos el número de tienda en Int64
    df["sales"] = pd.to_numeric(df["sales"], errors="coerce").fillna(0.0) #nos permite rellenar los Nan con 0
    df["onpromotion"] = pd.to_numeric(df["onpromotion"], errors="coerce").fillna(0).astype(int) #si falta, entonces ponemos 0. Pasamos a entero
    
    if "year" not in df.columns: #si el csv viene con la columna year entonces lo usa
        df["year"] = df["date"].dt.year
    if "month" not in df.columns:
        df["month"] = df["date"].dt.month
    if "week" not in df.columns:
        df["week"] = df["date"].dt.isocalendar().week.astype(int)
    #hacemos esto con las columnas year,month,week por  si no vienen ya definidas (permite robustez en el código)
    
    return df

df = load_data() 
######################################################################

#Tabla auxiliar de transacciones.

#El problema es que transactions suele venir repetido para cada family 
#de esa tienda y fecha.

#Para solucionarlo nos creamos un dataframe de transacciones que no tenga
#duplicados. Es decir, que tenga una sola fila por (date,store). Con esto
#nos evitaremos sumar transacciones varias veces.

@st.cache_data
def build_transactions_table(df_):
    cols = ["date", "store_nbr", "state", "city", "transactions", "year"]
    cols = [c for c in cols if c in df_.columns] #verificamos que son columnas existentes del dataframe
    base = df_[cols].drop_duplicates(subset=["date", "store_nbr"]) #nos quedamos con una sola fila
    base["transactions"] = pd.to_numeric(base["transactions"], errors="coerce").fillna(0.0) #si no hay transacción 0
    return base

df_tx = build_transactions_table(df)

#######################################################################


######################################################################
st.title("📈 Dashboard de Ventas (Streamlit)")
st.caption("KPIs y visualizaciones para CEO y Dirección de Ventas")

with st.sidebar: #nos permite creaer un selector de fecha
    st.header("Controles")
    st.write("Este panel filtra el dataset completo.")

    #definimos el rango con min y max de la fecha
    min_date = df["date"].min() 
    max_date = df["date"].max()

    date_range = st.date_input(
        "Rango de fechas",
        value=(min_date.date(), max_date.date()),
        min_value=min_date.date(),
        max_value=max_date.date(),
    ) #devuelve una tupla con la fecha de inicio y fecha final (date_inicio, date_fin)
    
    start_date = pd.to_datetime(date_range[0]) #fecha de inicio
    end_date = pd.to_datetime(date_range[1]) + pd.Timedelta(days=1) - pd.Timedelta(seconds=1) #si solo consideramos el final python excluye todo el día 31 salvo las ventas a medianoche. Por tanto esta línea sirve para incluir todo el último día seleccionado

df_f = df[(df["date"] >= start_date) & (df["date"] <= end_date)].copy() #nos permite quedarnos con las fechas que estén dentro dentro del rango elegido -- df_f son las ventas (por producto)
df_tx_f = df_tx[(df_tx["date"] >= start_date) & (df_tx["date"] <= end_date)].copy() #transacciones (una fila por tienda y día)

tabs = st.tabs(["1) Visión global", "2) Por tienda", "3) Por estado", "4) Insights extra"])

# Se aplica un filtro global de fechas que nos permite analizar
# cualquier periodo del dataset. Esto facilita el estudio de la 
#evolución temporal de las ventas.

#######################################################################################

########################################################################################

#PESTAÑA 1 CON VISIÓN GLOBAL DE LAS VENTAS
with tabs[0]:
    st.subheader("1) Visión global de las ventas")
    
    #La pestaña de Visión Global nos ofrece una primera aproximación al comportamiento más general.
    #Nos permite mostrar indicadores básicos sobre el dataset así como análisis agregados de ventas
    #por producto y por tienda.
    #Además, se permite estudiar la estacionalidad de las ventas con varios promedios temporales y 
    #eso nos ayuda a entender qué patrones se repiten a lo largo del año de manera visual y rápida.
    

    ########################### - CONTEO GENERAL - ###################################
    total_stores = int(df_f["store_nbr"].nunique()) #nos permite determinar cúantas tiendes distintas hay en el periodo que hemos seleccionado
    total_products = int(df_f["family"].nunique()) if "family" in df_f.columns else 0 #determina cúantas familias de producto distintas se venden
    total_states = int(df_f["state"].nunique()) if "state" in df_f.columns else 0 #determina en cúantos estados opera la empresa

    
    ym = df_f["date"].dt.to_period("M").astype(str) #nos permite ver durante cúantos meses hay información disponible
    total_months = int(ym.nunique()) #cuenta cúantos meses distintos hay

    c1, c2, c3, c4 = st.columns(4) #nos permite crear cuatro columnas visuales
    c1.metric("Nº total de tiendas", f"{total_stores:,}")
    c2.metric("Nº total de productos (families)", f"{total_products:,}")
    c3.metric("Nº de estados", f"{total_states:,}")
    c4.metric("Nº de meses con datos", f"{total_months:,}")

    st.divider() #separador visual
    
    
    #Nos permite estructurar el dataset. Nos da el número total de tiendas, familias
    #del producto, estados y meses con datos disponibles en el periodo que hemos seleccionado
    
    ##################################################################################
    
    
    ############################# - ANÁLISIS EN TÉRMINOS MEDIOS - #####################
    st.subheader("b) Análisis en términos medios")

    #--> TOP 10 PRODUCTOS MÁS VENDIDOS
    top_products = (
        df.groupby("family")["sales"]
        .sum()
        .sort_values(ascending=False)
        .head(10)
        .reset_index()
    ) 
    #agrupamos las ventas por familia de producto y calculamos la suma total
    #de ventas para cada una de ellas. Luego ordenamos de mayor a menor
    #y seleccionamos las 10 familia con mayor volumen de ventas acumuladas

    fig_top_products = px.bar(
        top_products,
        x="sales",
        y="family",
        orientation="h",
        title="Top 10 productos más vendidos",
        color="sales",
        color_continuous_scale="Blues"
    )
    #creamos un gráfico de barras horizontal para visualizar el ranking
    #de las 10 familias con el mayor volumen de ventas. El eje x representa
    #las ventas totales y el eje Y las familias de producto. El color refuerza
    #visualmente la magnitud de las ventas.
    

    fig_top_products.update_layout(
        yaxis=dict(categoryorder="total ascending"),
        height=450
    )
    #ajustamos el orden del eje Y para que las barras aparezcan ordenadas de menor
    #a mayor venta y fijamos altura del gráfico

    st.plotly_chart(fig_top_products, use_container_width=True)
    #mostramos el gráfico usando todo el ancho disponible del contenedor.

    #--> DISTRIBUCIÓN DE VENTAS POR TIENDAS

    sales_store = (
        df.groupby("store_nbr")["sales"]
        .sum()
        .sort_values(ascending=False)
        .reset_index()
    )
    #agrupamos las ventas por tienda y calculamos el volumen total de ventas
    #acumuladas en cada una de ellas. Así comparamos el peso de cada tiendo dentro
    #de ese conjunto

    
    sales_store["store_nbr"] = sales_store["store_nbr"].astype(str)
    #convertimos el identificador de tienda a string para que ploty lo pueda tratar como variable categórica.

    fig_store_all = px.bar(
        sales_store,
        x="store_nbr",
        y="sales",
        title="Ventas totales por tienda",
        color="sales",
        color_continuous_scale="Teal"
    )
    #generamos un gráfico de barras que representa las ventas totales acumuladas
    #por tienda. 

    fig_store_all.update_layout(
        xaxis_title="Tienda",
        yaxis_title="Ventas totales",
        height=500,
        xaxis=dict(
            type="category",
            categoryorder="total descending",   # ordenadas de mayor a menor
            tickangle=-45                      # gira etiquetas para que se lean bien
        )
    )
    #configuramos el layout del gráfico. Creando etiquetas para ejes, fijando altura y ordenando tiendas de mayor a menor venta

    st.plotly_chart(fig_store_all, use_container_width=True)

    # --> TOP 10 TIENDAS CON MÁS VENTAS EN PRODUCTOS EN PROMOCIÓN
    
    promo_sales = (
        df[df["onpromotion"] > 0]
        .groupby("store_nbr")["sales"]
        .sum()
        .sort_values(ascending=False)
        .head(10)
        .reset_index()
    )
    #filtramos los registros donde hay al menos un producto en promoción
    #agrupamos por tienda para sumar el volumen de ventas asociado a esos registros 
    #con promoción.
    #Las ordenamos de mayor a menor y nos quedamos con las 10 con más ventas.

    promo_sales["store_nbr"] = promo_sales["store_nbr"].astype(str) #forzamos sotre_nbr a categórico para que funcione bien con ploty
    order = promo_sales.sort_values("sales")["store_nbr"].tolist() #definimos el orden exacto de las categorías según el ranking

    fig_top_promo = px.bar(
        promo_sales,
        x="sales",
        y="store_nbr",
        orientation="h", #para poner las barras en horizontal
        title="Top 10 tiendas con más ventas en productos en promoción",
        color="sales",
        color_continuous_scale="Oranges"
    )

    fig_top_promo.update_layout(
        yaxis=dict(
            type="category",
            categoryorder="array",
            categoryarray=order,
            title="Tienda"
        ),
        xaxis_title="Ventas",
        height=450
    )

    st.plotly_chart(fig_top_promo, use_container_width=True)
    #######################################################################################
    
    ############################ - Estacionalidad - #######################################
    st.markdown("### c) Estacionalidad de las ventas")
    # Base correcta para estacionalidad: 1 fila por día (ventas totales diarias)
    daily_sales = df_f.groupby("date", as_index=False)["sales"].sum()
    daily_sales["day_of_week"] = daily_sales["date"].dt.day_name()
    daily_sales["week"] = daily_sales["date"].dt.isocalendar().week.astype(int)
    daily_sales["month"] = daily_sales["date"].dt.month

    #--> DÍA DE LA SEMANA CON MÁS VENTAS
    # --> DÍA DE LA SEMANA CON MÁS VENTAS (media diaria real)
    day_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    dow_mean = daily_sales.groupby("day_of_week", as_index=False)["sales"].mean()

    dow_mean["day_of_week"] = pd.Categorical(dow_mean["day_of_week"], categories=day_order, ordered=True)
    dow_mean = dow_mean.sort_values("day_of_week")

    fig_dow = px.bar(dow_mean, x="day_of_week", y="sales", title="Ventas medias diarias por día de la semana")
    st.plotly_chart(fig_dow, use_container_width=True)

    # --> VOLUMEN MEDIO POR SEMANA DEL AÑO (media diaria real)
    week_mean = daily_sales.groupby("week", as_index=False)["sales"].mean().sort_values("week")
    fig_week = px.line(week_mean, x="week", y="sales", markers=True, title="Ventas medias diarias por semana del año")
    st.plotly_chart(fig_week, use_container_width=True)

    # --> VOLUMEN MEDIO POR MES (media diaria real)
    month_mean = daily_sales.groupby("month", as_index=False)["sales"].mean().sort_values("month")
    fig_month = px.line(month_mean, x="month", y="sales", markers=True, title="Ventas medias diarias por mes")
    st.plotly_chart(fig_month, use_container_width=True)

    ########################################################################################
    

###########################################################################################
#Pestaña 2- Análisis por tienda
with tabs[1]: #segunda pestaña
    st.subheader("2) Análisis por tienda (store_nbr)")

    stores = sorted([int(x) for x in df_f["store_nbr"].dropna().unique()]) #todas las tiendas distintas del dataset filtrado por fecha, eliminamos valores vacíos, aseguramos que cada tienda sea un entero y ordenamos las tiendas de menor a mayor. Obtenemos [1,2,3,...]
    store_sel = st.selectbox("Selecciona una tienda", options=stores) #creamos el selector de tiendas (desplegable con todas las tiendas)

    dstore = df_f[df_f["store_nbr"] == store_sel].copy() #filtramos el datafram. Nos quedamos solo con las filas cuya tienda sea la seleccionada

    # --> VENTAS TOTALES POR AÑO
    sales_year = dstore.groupby("year", as_index=False)["sales"].sum().sort_values("year") #agrupamos todas las ventas de la tienda por año y sumamos las ventas. Las ordenamos por orden cronológico
    fig_sales_year = px.bar(sales_year, x="year", y="sales", title=f"Ventas totales por año — Tienda {store_sel}") #creamos un gráfico de barras para la visualización con los años en eje x y las ventas en eje y

    # --> TOTAL DE PRODUCTOS VENDIDOS
    # "sales"  = unidades/ventas agregadas
    total_products_sold = float(dstore["sales"].sum()) #sumamos la columna sales

    # --> TOTAL DE PRODUCTOS VENDIDOS EN PROMOCIÓN
    promo_sold = float(dstore.loc[dstore["onpromotion"] > 0, "sales"].sum()) #Seleccionamos las filas en promoción y nos quedamos con la columna sales. Sumamos las ventas
    #de esta manera tenemos cúanto ha vendido esta tienda gracias a las promociones
    

    m1, m2, m3 = st.columns(3)
    m1.metric("Ventas totales (suma sales)", f"{total_products_sold:,.2f}")
    m2.metric("Ventas en promoción (suma sales)", f"{promo_sold:,.2f}")
    m3.metric("Nº familias distintas vendidas", f"{int(dstore['family'].nunique()):,}")

    st.plotly_chart(fig_sales_year, use_container_width=True) #mostrar gráfica de venta totales por año de esa tienda
    
    #Se permite seleccionar una tienda concreta para estudiar la evolución temporal de sus ventas, el volumen total vendido
    #y la parte correspondiente a los productos en promoción.
###################################################################################################


#################################################################################################
#Pestaña 3 - Análisis por estado
with tabs[2]: #tercera pestaña
    st.subheader("3) Análisis por estado (state)")

    if "state" not in df_f.columns: #comprobamos que el dataset tiene la columna estado, le da robustez al código
        st.error("No existe la columna 'state' en el dataset.")
    else:
        states = sorted([str(x) for x in df_f["state"].dropna().unique()]) #listamos los estados distintos en el periodo filtrado por fechas, luego elimina valores vacíos y termina por asegurar que todos sean texto
        state_sel = st.selectbox("Selecciona un estado", options=states) #el usuario elige en el selectbox un estado


        dstate = df_f[df_f["state"] == state_sel].copy() #nos quedamos solo con las filas de ventas que pertenecen a este estado
        dstate_tx = df_tx_f[df_tx_f["state"] == state_sel].copy() #el enunciado pide transacciones, no ventas entonces conseguimos una versión limpia de transacciones que cumple que por fila hay una tienda y un día

        # --> NÚMERO TOTAL DE TRANSACCIONES POR AÑO
        tx_year = (
            dstate_tx.groupby("year", as_index=False)["transactions"]
            .sum()
            .sort_values("year")
        ) #agrupa las transacciones del estado seleccionado por el usuario por año, luego suma las transacciones y ordena por orden cronológico
        fig_tx_year = px.bar(tx_year, x="year", y="transactions", title=f"Transacciones totales por año — {state_sel}")
        st.plotly_chart(fig_tx_year, use_container_width=True) #visualizamos el resultado con un gráfico de barras con los años en eje x y las transacciones en el eje y

        # --> RANKING DE TIENDAS CON MÁSA VENTAS EN EL ESTADO SELECCIONADO
        state_store_sales = (
            dstate.groupby("store_nbr", as_index=False)["sales"]   # OJO: dstate, no dstate_tx
            .sum()
            .sort_values("sales", ascending=False)
            .head(10)
        )

        # Forzamos categórico para que NO haya huecos
        state_store_sales["store_nbr"] = state_store_sales["store_nbr"].astype(str)

        # Orden explícito (ranking): menor->mayor para que el mayor quede arriba en horizontal
        order = state_store_sales.sort_values("sales")["store_nbr"].tolist()

        fig_state_store = px.bar(
            state_store_sales,
            x="sales",
            y="store_nbr",
            orientation="h",
            title=f"Ranking de tiendas con más ventas — {state_sel}",
            color_continuous_scale="Blues"
        )

        fig_state_store.update_layout(
            yaxis=dict(
                type="category",
                categoryorder="array",
                categoryarray=order,
                title="Tienda"
            ),
            xaxis_title="Ventas",
            height=420
        )
        st.plotly_chart(fig_state_store, use_container_width=True)
        
        #-->PRODUCTO MÁS VENDIDO (en el estado seleccionado)
        
        top_product_state = (
            dstate.groupby("family", as_index=False)["sales"]
            .sum()
            .sort_values("sales", ascending=False)
            .head(1)
        ) #agrupamos ventas por producto, sumamos las ventas y ordenamos de mayor a menor y nos quedamos con el primero
        #con esto tenemos el producto más vendido en ese estado

        if len(top_product_state) > 0:
            fam = top_product_state.iloc[0]["family"]
            val = float(top_product_state.iloc[0]["sales"])
            #extraemos nombre y ventas
            st.metric("Producto más vendido (en el estado)", f"{fam}", f"{val:,.2f} ventas") #imprimimos el KPI claro para el CEO

            top10_products_state = (
                dstate.groupby("family", as_index=False)["sales"]
                .sum()
                .sort_values("sales", ascending=False)
                .head(10)
            )
            fig_top10_products_state = px.bar(
                top10_products_state,
                x="sales",
                y="family",
                orientation="h",
                title=f"Top 10 productos — {state_sel}",
            )
            fig_top10_products_state.update_layout(yaxis={"categoryorder": "total ascending"})
            st.plotly_chart(fig_top10_products_state, use_container_width=True)
        else:
            st.info("No hay datos suficientes para calcular el producto más vendido.")
        #En esta pestaña hemos estudiado el análisis por estado del comportamiento comercial de una región concreta.
        #Hemos separado el análisis de transacciones del análisis de ventas, usando un datafram específico sin duplicados
        #para evitar el sobreconteo. Nos permite analizar la activdad anuel y ver las tiendas
        #con mayor volumen de ventas en cada estado.

#################################################################################################


        
################################################################################################
#Pestaña 4
with tabs[3]:
    st.subheader("4) Insights extra para acelerar conclusiones")

    st.markdown("### 4.1 ¿Qué peso tienen las promociones?")
    #Analizamos qué proporción del volumen total de ventas está asociada a registros en lo que hay al menos un producto que está en promoción
    total_sales = float(df_f["sales"].sum()) #calculamos el volumen total de ventas del dataset filtrado y convertimos a float
    promo_sales = float(df_f.loc[df_f["onpromotion"] > 0, "sales"].sum())#calculamos el volumen de ventas asociado a eso registros dónde hay al menos un producto en promoción
    share = (promo_sales / total_sales * 100) if total_sales > 0 else 0.0 #definimos el porcentaje que representan esas ventas en promoción sobre el total de ventas

    c1, c2, c3 = st.columns(3)
    c1.metric("Ventas totales", f"{total_sales:,.2f}")
    c2.metric("Ventas en promoción", f"{promo_sales:,.2f}")
    c3.metric("% ventas promo", f"{share:,.2f}%")

    promo_comp = pd.DataFrame({
        "tipo": ["En promoción", "No promoción"],
        "sales": [promo_sales, total_sales - promo_sales],
    })
    #creamos un dataframe auxiliar para poder comparar gráficamente el volumen de ventas en promoción frente al resto de ventas
    fig_pie = px.pie(promo_comp, names="tipo", values="sales", title="Distribución de ventas: promoción vs no promoción") #generamos el gráfico ciruclar
    st.plotly_chart(fig_pie, use_container_width=True)

    st.markdown("### 4.2 Evolución temporal (ventas diarias + media móvil)")
    #analizamos la evolución temporal de las ventas diarias para ver las tendencias generales.
    daily = df_f.groupby("date", as_index=False)["sales"].sum().sort_values("date") #agregamos las ventas por día obteniendo una serie temporal con una única observación por fecha.
    daily["rolling_14"] = daily["sales"].rolling(14, min_periods=1).mean() #aquí se calcula una media móvil de 14 días que permite suavizar la serie tiemporal y así identificamos mejor las tendencias a medio plazo

    fig_daily = px.line(daily, x="date", y=["sales", "rolling_14"], title="Ventas diarias y media móvil (14 días)")
    st.plotly_chart(fig_daily, use_container_width=True)
    #en un mismo gráfico ponemos las ventas diarias reales y su media móvil creada antes

    st.markdown("### 4.3 Ranking de estados por ventas (visión rápida)")
    #Damos una visión del rendimiento por estado que es útil para identificar regiones con más peso en el volumen de ventas
    if "state" in df_f.columns: #miramos que la columna estado existe
        state_rank = (
            df_f.groupby("state", as_index=False)["sales"]
            .sum()
            .sort_values("sales", ascending=False)
            .head(15)
        ) #calculamos el ranking de los 15 estados con mayor volumen de ventas acumuladas
        fig_state_rank = px.bar(state_rank, x="sales", y="state", orientation="h", title="Top estados por ventas (Top 15)")
        fig_state_rank.update_layout(yaxis={"categoryorder": "total ascending"})
        st.plotly_chart(fig_state_rank, use_container_width=True)
        #representamos el ranking con gráfico de barras horizontal y ordenamos visualmente los estados d emenor a mayor venta
        
    #Hemos añadido en esta pestaña un análisis complementario para sacar conclusiones más rápidamente sobre ventas, evolución temporal (suavizada con la media móvil) y un ranking geográfico simplificado.
        
