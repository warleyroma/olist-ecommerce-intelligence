from pathlib import Path
import os, json
import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go

BASE_DIR = Path(__file__).resolve().parent
RAW_DIR = BASE_DIR / "data" / "raw"
DATASET = "olistbr/brazilian-ecommerce"

st.set_page_config(page_title="Olist | E-commerce Intelligence", page_icon="🛒", layout="wide", initial_sidebar_state="collapsed")

# Paleta e acabamento inspirados na referência enviada
NAVY = "#075B83"
BLUE = "#5B9BC2"
LIGHT_BLUE = "#A9CDE2"
RED = "#D66B70"
GREEN = "#58A65C"
BG = "#F4F7FA"

st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
html, body, [class*='css'] {{ font-family: Inter, sans-serif; }}
.stApp {{ background: {BG}; }}
.block-container {{ padding-top: 0.10rem; padding-bottom: 1.2rem; max-width: 1600px; }}
[data-testid='stAppViewBlockContainer'] {{ padding-top: 0.10rem; }}
[data-testid='stHeader'] {{ height: 1.8rem; }}
header[data-testid='stHeader'] {{ background: transparent; }}
div[data-testid='stMetric'] {{ background: white; border: 1px solid #E5EBF0; padding: 13px 16px; border-radius: 5px; min-height: 104px; }}
div[data-testid='stMetricLabel'] {{ color: #536575; font-size: 0.82rem; }}
div[data-testid='stMetricValue'] {{ color: #164B68; font-size: 1.75rem; }}
.section-bar {{ background:{NAVY}; color:white; font-weight:600; text-align:center; padding:7px 10px; margin: 2px 0 8px 0; border-radius:2px; font-size:0.88rem; }}
.insight-box {{ background:#EAF2F7; border-left:4px solid {NAVY}; padding:9px 12px; margin:0 0 10px 0; color:#29485D; font-size:0.80rem; line-height:1.45; border-radius:2px; }}
.brand {{ display:flex; align-items:center; gap:10px; padding:4px 0 10px 0; }}
.brand-mark {{ width:34px; height:34px; border-radius:50%; background:linear-gradient(135deg,#0C4772,#23A6A6); color:white; display:flex; align-items:center; justify-content:center; font-weight:700; font-size:17px; }}
.brand-name {{ color:#173F5A; font-size:1.45rem; font-weight:700; letter-spacing:-1px; }}
.brand-sub {{ color:#52697B; font-size:0.67rem; margin-top:-4px; }}
.small-note {{ color:#7B8790; font-size:0.72rem; }}
[data-testid='stTabs'] button {{ font-size:0.82rem; }}
[data-testid='stPlotlyChart'] {{ background:white; border:1px solid #E5EBF0; border-radius:4px; padding:3px; }}
</style>
""", unsafe_allow_html=True)

FILES = {
    "orders": "olist_orders_dataset.csv",
    "customers": "olist_customers_dataset.csv",
    "items": "olist_order_items_dataset.csv",
    "payments": "olist_order_payments_dataset.csv",
    "reviews": "olist_order_reviews_dataset.csv",
    "products": "olist_products_dataset.csv",
    "sellers": "olist_sellers_dataset.csv",
    "translation": "product_category_name_translation.csv",
}


def prepare_kaggle_credentials():
    """Cria o arquivo de credenciais a partir dos Secrets do Streamlit, se configurados."""
    try:
        username = st.secrets.get("KAGGLE_USERNAME", "")
        key = st.secrets.get("KAGGLE_KEY", "")
    except Exception:
        username = os.getenv("KAGGLE_USERNAME", "")
        key = os.getenv("KAGGLE_KEY", "")
    if username and key:
        kaggle_dir = Path.home() / ".kaggle"
        kaggle_dir.mkdir(parents=True, exist_ok=True)
        cred_file = kaggle_dir / "kaggle.json"
        cred_file.write_text(json.dumps({"username": username, "key": key}), encoding="utf-8")
        try:
            cred_file.chmod(0o600)
        except Exception:
            pass


def download_dataset():
    """Baixa e extrai o dataset usando a API Python oficial do Kaggle.

    Não usa `python -m kaggle`: a distribuição atual do pacote Kaggle
    não disponibiliza necessariamente o módulo kaggle.__main__.
    """
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    prepare_kaggle_credentials()

    try:
        from kaggle.api.kaggle_api_extended import KaggleApi

        api = KaggleApi()
        api.authenticate()
        api.dataset_download_files(
            DATASET,
            path=str(RAW_DIR),
            unzip=True,
            quiet=False,
        )
    except Exception as exc:
        raise RuntimeError(
            "Falha ao autenticar ou baixar o dataset pela API do Kaggle. "
            "Confira KAGGLE_USERNAME e KAGGLE_KEY nos Secrets do Streamlit, "
            "e verifique se sua conta Kaggle aceitou as regras do dataset. "
            f"Detalhes: {exc}"
        ) from exc

    missing_after_download = [name for name in FILES.values() if locate_file(name) is None]
    if missing_after_download:
        raise RuntimeError(
            "Download concluído, mas estes CSVs não foram encontrados em data/raw: "
            + ", ".join(missing_after_download)
        )


def locate_file(filename):
    direct = RAW_DIR / filename
    if direct.exists():
        return direct
    matches = list(RAW_DIR.rglob(filename))
    return matches[0] if matches else None


def load_csv(key):
    filename = FILES[key]
    path = locate_file(filename)
    if path is None:
        raise FileNotFoundError(f"Não encontrei {filename} em {RAW_DIR}")
    return pd.read_csv(path, low_memory=False)


@st.cache_data(show_spinner="Lendo e preparando os dados da Olist...")
def load_data():
    orders = load_csv("orders")
    customers = load_csv("customers")
    items = load_csv("items")
    products = load_csv("products")
    sellers = load_csv("sellers")
    payments = load_csv("payments")
    reviews = load_csv("reviews")
    translation = load_csv("translation")

    for col in ["order_purchase_timestamp", "order_delivered_customer_date", "order_estimated_delivery_date"]:
        orders[col] = pd.to_datetime(orders[col], errors="coerce")
    products = products.merge(translation, on="product_category_name", how="left")
    products["category"] = products["product_category_name_english"].fillna(products["product_category_name"]).fillna("Sem categoria")

    # Uma linha por item: evita multiplicação de faturamento ao relacionar pagamentos/avaliações.
    sales = items.merge(orders, on="order_id", how="left")
    sales = sales.merge(customers[["customer_id", "customer_unique_id", "customer_state", "customer_city"]], on="customer_id", how="left")
    sales = sales.merge(products[["product_id", "category"]], on="product_id", how="left")
    sales = sales.merge(sellers[["seller_id", "seller_state"]], on="seller_id", how="left")
    sales["category"] = sales["category"].fillna("Sem categoria")
    sales["purchase_month"] = sales["order_purchase_timestamp"].dt.to_period("M").dt.to_timestamp()
    sales["is_delayed"] = (
        sales["order_delivered_customer_date"].notna()
        & sales["order_estimated_delivery_date"].notna()
        & (sales["order_delivered_customer_date"] > sales["order_estimated_delivery_date"])
    )
    sales["delivery_days"] = (sales["order_delivered_customer_date"] - sales["order_purchase_timestamp"]).dt.total_seconds() / 86400

    # Agrega tabelas de granularidade diferente antes de qualquer relacionamento com vendas.
    pay = payments.groupby("order_id", as_index=False).agg(payment_value_total=("payment_value", "sum"), payment_type=("payment_type", lambda x: x.mode().iloc[0] if not x.mode().empty else "Não informado"), installments=("payment_installments", "max"))
    rev = reviews.groupby("order_id", as_index=False).agg(review_score=("review_score", "mean"))
    order_level = orders.merge(customers[["customer_id", "customer_unique_id", "customer_state", "customer_city"]], on="customer_id", how="left")
    order_level = order_level.merge(pay, on="order_id", how="left").merge(rev, on="order_id", how="left")
    return sales, order_level, products, sellers, payments, reviews


def brl(value):
    return (f"R$ {value:,.2f}").replace(",", "X").replace(".", ",").replace("X", ".")


def section(title):
    st.markdown(f"<div class='section-bar'>{title}</div>", unsafe_allow_html=True)


def insight(text):
    """Apresenta a pergunta de negócio e orienta a leitura do gráfico."""
    st.markdown(
        f"<div class='insight-box'>{text}</div>",
        unsafe_allow_html=True,
    )


def chart_layout(fig, height=300):
    fig.update_layout(height=height, margin=dict(l=12, r=12, t=15, b=12), paper_bgcolor="white", plot_bgcolor="white", font=dict(family="Inter", size=10, color="#526575"), legend=dict(orientation="h", y=-0.22), hoverlabel=dict(bgcolor="white"))
    fig.update_xaxes(showgrid=False, linecolor="#E8EDF1")
    fig.update_yaxes(gridcolor="#EDF1F4", zeroline=False)
    return fig


def filter_data(sales, order_level):
    st.markdown("<div class='small-note'>FILTROS DO PAINEL</div>", unsafe_allow_html=True)
    f1, f2, f3, f4 = st.columns([1.4, 1, 1, 1.4])
    min_date = sales["order_purchase_timestamp"].min().date()
    max_date = sales["order_purchase_timestamp"].max().date()
    with f1:
        date_range = st.date_input("Período da compra", value=(min_date, max_date), min_value=min_date, max_value=max_date)
    with f2:
        states = ["Todos"] + sorted(sales["customer_state"].dropna().unique().tolist())
        state = st.selectbox("Estado", states)
    with f3:
        cities = ["Todas"] + sorted(sales["customer_city"].dropna().unique().tolist())
        city = st.selectbox("Cidade", cities)
    with f4:
        categories = ["Todas"] + sorted(sales["category"].dropna().unique().tolist())
        category = st.selectbox("Categoria de produto", categories)
    if isinstance(date_range, tuple) and len(date_range) == 2:
        start, end = pd.Timestamp(date_range[0]), pd.Timestamp(date_range[1]) + pd.Timedelta(days=1) - pd.Timedelta(seconds=1)
    else:
        start, end = pd.Timestamp(min_date), pd.Timestamp(max_date) + pd.Timedelta(days=1)
    mask = sales["order_purchase_timestamp"].between(start, end)
    if state != "Todos": mask &= sales["customer_state"] == state
    if city != "Todas": mask &= sales["customer_city"] == city
    if category != "Todas": mask &= sales["category"] == category
    filtered = sales.loc[mask].copy()
    order_ids = filtered["order_id"].dropna().unique()
    orders_filtered = order_level[order_level["order_id"].isin(order_ids)].copy()
    return filtered, orders_filtered


def overview(sales, orders, products, sellers, payments, reviews):
    st.markdown("<div class='brand'><div class='brand-mark'>O</div><div><div class='brand-name'>Olist</div><div class='brand-sub'>E-COMMERCE INTELLIGENCE</div></div></div>", unsafe_allow_html=True)
    sales, orders = filter_data(sales, orders)
    revenue = sales["price"].sum()
    n_orders = sales["order_id"].nunique()
    n_customers = sales["customer_unique_id"].nunique()
    n_products = products["product_id"].nunique() if products is not None else sales["product_id"].nunique()
    n_sellers = sellers["seller_id"].nunique() if sellers is not None else sales["seller_id"].nunique()
    avg_review = orders["review_score"].mean()
    delayed = orders["order_delivered_customer_date"].notna() & orders["order_estimated_delivery_date"].notna() & (orders["order_delivered_customer_date"] > orders["order_estimated_delivery_date"])
    delay_rate = delayed.mean() * 100 if len(orders) else 0

    kpis = st.columns(5)
    values = [("Faturamento de itens", brl(revenue)), ("Número de pedidos", f"{n_orders:,}".replace(",", ".")), ("Clientes únicos", f"{n_customers:,}".replace(",", ".")), ("Produtos vendidos", f"{n_products:,}".replace(",", ".")), ("Vendedores", f"{n_sellers:,}".replace(",", "."))]
    for col, (label, value) in zip(kpis, values):
        col.metric(label, value)

    left, right = st.columns([0.39, 0.61], gap="small")
    with left:
        section("ONDE ESTÃO OS CLIENTES E A RECEITA?")
        insight("O tamanho dos pontos representa a quantidade de pedidos; a intensidade da cor representa o faturamento. Observe os estados que concentram maior participação para identificar os principais mercados da operação.")
        # Coordenadas aproximadas dos centroides estaduais para uma visão comparativa por UF.
        coords = {"AC":(-9.02,-70.81),"AL":(-9.57,-36.78),"AM":(-3.47,-65.10),"AP":(1.41,-51.77),"BA":(-12.96,-41.70),"CE":(-5.20,-39.53),"DF":(-15.79,-47.88),"ES":(-19.19,-40.34),"GO":(-15.98,-49.86),"MA":(-5.42,-45.44),"MG":(-18.51,-44.56),"MS":(-20.77,-54.78),"MT":(-12.64,-55.42),"PA":(-3.79,-52.48),"PB":(-7.12,-36.72),"PE":(-8.38,-37.86),"PI":(-7.72,-42.73),"PR":(-24.89,-51.55),"RJ":(-22.25,-42.66),"RN":(-5.81,-36.59),"RO":(-10.83,-63.34),"RR":(2.05,-61.40),"RS":(-30.17,-53.50),"SC":(-27.45,-50.95),"SE":(-10.57,-37.45),"SP":(-22.19,-48.79),"TO":(-10.25,-48.25)}
        geo = sales.groupby("customer_state", as_index=False).agg(revenue=("price","sum"), orders=("order_id","nunique"))
        geo["lat"] = geo["customer_state"].map(lambda x: coords.get(x, (None,None))[0])
        geo["lon"] = geo["customer_state"].map(lambda x: coords.get(x, (None,None))[1])
        geo = geo.dropna(subset=["lat","lon"])
        fig_map = px.scatter_geo(geo, lat="lat", lon="lon", size="orders", color="revenue", hover_name="customer_state", hover_data={"revenue":":,.2f","orders":True,"lat":False,"lon":False}, color_continuous_scale=[[0,"#D9EAF3"],[0.55,"#69A9CE"],[1,"#075B83"]], size_max=32)
        fig_map.update_geos(scope="south america", showcountries=True, countrycolor="#C8D1D8", showland=True, landcolor="#F1F3F4", showocean=True, oceancolor="#FFFFFF", showcoastlines=True, coastlinecolor="#CBD4DA", lataxis_range=[-35,6], lonaxis_range=[-75,-32], fitbounds="locations")
        fig_map.update_layout(height=370, margin=dict(l=0,r=0,t=0,b=0), paper_bgcolor="white", coloraxis_colorbar=dict(title="Faturamento", tickprefix="R$", thickness=9))
        st.plotly_chart(fig_map, use_container_width=True, config={"displayModeBar":False})
        st.caption("Distribuição por estado do cliente. Pontos posicionados em centroides estaduais.")
    with right:
        section("COMO PEDIDOS E FATURAMENTO EVOLUÍRAM?")
        insight("As barras mostram a quantidade de pedidos e a linha mostra o faturamento mensal. Compare os movimentos: quando a receita cresce mais ou menos que os pedidos, pode haver mudança no valor médio vendido.")
        trend = sales.groupby("purchase_month", as_index=False).agg(orders=("order_id","nunique"), revenue=("price","sum")).sort_values("purchase_month")
        fig = go.Figure()
        fig.add_trace(go.Bar(x=trend["purchase_month"], y=trend["orders"], name="Pedidos", marker_color=BLUE, yaxis="y"))
        fig.add_trace(go.Scatter(x=trend["purchase_month"], y=trend["revenue"], name="Faturamento", mode="lines+markers", line=dict(color=RED,width=2.5), yaxis="y2"))
        fig.update_layout(yaxis=dict(title="Pedidos", gridcolor="#EDF1F4"), yaxis2=dict(title="Faturamento (R$)", overlaying="y", side="right", showgrid=False, tickprefix="R$ "), xaxis=dict(title=""), barmode="group", height=370, margin=dict(l=10,r=10,t=12,b=10), paper_bgcolor="white", plot_bgcolor="white", legend=dict(orientation="h",y=-0.2), font=dict(size=10,color="#526575"))
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar":False})

    c1, c2 = st.columns([0.62, 0.38], gap="small")
    with c1:
        section("QUAIS CATEGORIAS MAIS CONTRIBUEM PARA A RECEITA?")
        insight("Cada bloco representa o faturamento de uma categoria. Blocos maiores indicam maior contribuição financeira. Use a comparação para identificar categorias relevantes e possíveis concentrações de receita.")
        cat = sales.groupby("category", as_index=False).agg(revenue=("price","sum"), items=("order_item_id","count")).sort_values("revenue", ascending=False).head(18)
        fig_cat = px.treemap(cat, path=["category"], values="revenue", color="revenue", color_continuous_scale=["#C8E0EF", "#075B83"], hover_data={"items":True,"revenue":":,.2f"})
        fig_cat.update_traces(textinfo="label+value", texttemplate="%{label}<br>R$ %{value:,.0f}", textfont=dict(size=10))
        fig_cat.update_layout(height=300, margin=dict(l=3,r=3,t=3,b=3), paper_bgcolor="white", font=dict(size=10,color="#FFFFFF"), coloraxis_showscale=False)
        st.plotly_chart(fig_cat, use_container_width=True, config={"displayModeBar":False})
    with c2:
        section("QUAL É A PERCEPÇÃO DOS CLIENTES?")
        insight("A distribuição mostra a participação de cada nota nas avaliações registradas. Dê atenção às notas baixas, pois elas podem sinalizar problemas na experiência de compra ou entrega.")
        score = orders["review_score"].dropna().round().astype(int).value_counts().reindex([1,2,3,4,5], fill_value=0).reset_index()
        score.columns = ["Nota", "Avaliações"]
        fig_score = px.pie(score, names="Nota", values="Avaliações", hole=0, color="Nota", color_discrete_map={1:"#D85C61",2:"#E99A78",3:"#D7B66C",4:"#91B7A2",5:"#55A35C"})
        fig_score.update_traces(textposition="outside", texttemplate="%{label} estrelas<br>%{percent}", showlegend=False)
        fig_score.update_layout(height=300, margin=dict(l=5,r=5,t=5,b=5), paper_bgcolor="white", font=dict(size=10,color="#526575"))
        st.plotly_chart(fig_score, use_container_width=True, config={"displayModeBar":False})
    st.markdown(f"<div class='small-note'>Taxa de entregas atrasadas: <b>{delay_rate:.1f}%</b> &nbsp; | &nbsp; Nota média: <b>{avg_review:.2f}/5</b> &nbsp; | &nbsp; Fonte: Olist / Kaggle · Período histórico 2016–2018.</div>", unsafe_allow_html=True)


def detail_tabs(sales, orders, products, sellers, payments, reviews):
    tabs = st.tabs(["Visão Geral", "Análise de Pedidos", "Análise de Clientes", "Análise de Vendedores", "Pagamentos", "Frete e Entregas", "Produtos"])
    with tabs[0]:
        overview(sales, orders, products, sellers, payments, reviews)
    with tabs[1]:
        section("EM QUE ETAPA ESTÃO OS PEDIDOS?")
        insight("A distribuição por status revela a situação dos pedidos no fluxo operacional. Compare os pedidos concluídos com os ainda em processamento, cancelados ou indisponíveis para localizar possíveis pontos de atenção.")
        status = orders["order_status"].value_counts().rename_axis("Status").reset_index(name="Pedidos")
        st.plotly_chart(chart_layout(px.bar(status, x="Status", y="Pedidos", color="Status", color_discrete_sequence=[BLUE,NAVY,LIGHT_BLUE,RED])), use_container_width=True)
        st.dataframe(orders[["order_id","order_status","order_purchase_timestamp","customer_state"]].head(500), use_container_width=True, hide_index=True)
    with tabs[2]:
        section("ONDE A BASE DE CLIENTES SE CONCENTRA E QUANTOS VOLTAM A COMPRAR?")
        insight("O gráfico por estado mostra onde a base está concentrada. O gráfico de pedidos por cliente ajuda a distinguir compras únicas de recorrência, informação importante para avaliar retenção.")
        a,b = st.columns(2)
        with a:
            by_state = orders.groupby("customer_state", as_index=False).agg(clientes=("customer_unique_id","nunique")).sort_values("clientes",ascending=False).head(15)
            st.plotly_chart(chart_layout(px.bar(by_state.sort_values("clientes"),x="clientes",y="customer_state",orientation="h",color_discrete_sequence=[BLUE]),320),use_container_width=True)
        with b:
            repeat = orders.groupby("customer_unique_id")["order_id"].nunique().value_counts().sort_index().head(8).rename_axis("Pedidos por cliente").reset_index(name="Clientes")
            st.plotly_chart(chart_layout(px.bar(repeat,x="Pedidos por cliente",y="Clientes",color_discrete_sequence=[NAVY]),320),use_container_width=True)
    with tabs[3]:
        section("QUAIS VENDEDORES MAIS CONTRIBUEM PARA O FATURAMENTO?")
        insight("O ranking destaca os vendedores com maior faturamento associado aos itens vendidos. A tabela complementa a leitura com pedidos e itens, permitindo observar concentração e diferenças de escala.")
        seller = sales.groupby("seller_id",as_index=False).agg(faturamento=("price","sum"),pedidos=("order_id","nunique"),itens=("order_item_id","count")).sort_values("faturamento",ascending=False).head(20)
        st.plotly_chart(chart_layout(px.bar(seller.sort_values("faturamento"),x="faturamento",y="seller_id",orientation="h",color_discrete_sequence=[BLUE]),420),use_container_width=True)
        st.dataframe(seller, use_container_width=True, hide_index=True)
    with tabs[4]:
        section("QUAIS MEIOS MOVIMENTAM MAIS VALOR E MAIS TRANSAÇÕES?")
        insight("O gráfico de participação compara o valor financeiro por meio de pagamento; o gráfico de barras compara a quantidade de registros. As duas métricas respondem a perguntas diferentes e devem ser analisadas em conjunto.")
        p = payments.groupby("payment_type",as_index=False).agg(valor=("payment_value","sum"),transacoes=("order_id","count"))
        a,b = st.columns(2)
        with a: st.plotly_chart(chart_layout(px.pie(p,names="payment_type",values="valor",hole=.45)),use_container_width=True)
        with b: st.plotly_chart(chart_layout(px.bar(p,x="payment_type",y="transacoes",color_discrete_sequence=[BLUE])),use_container_width=True)
    with tabs[5]:
        section("A ENTREGA ACONTECE NO PRAZO PROMETIDO?")
        insight("Compare o prazo médio realizado com o estimado e observe o percentual de entregas no prazo. O histograma mostra a dispersão dos dias de entrega e ajuda a identificar atrasos mais longos.")
        delivered = orders.dropna(subset=["order_delivered_customer_date","order_estimated_delivery_date","order_purchase_timestamp"]).copy()
        delivered["dias_real"] = (delivered["order_delivered_customer_date"]-delivered["order_purchase_timestamp"]).dt.days
        delivered["dias_estimado"] = (delivered["order_estimated_delivery_date"]-delivered["order_purchase_timestamp"]).dt.days
        delivered["pontualidade"] = (delivered["order_delivered_customer_date"]<=delivered["order_estimated_delivery_date"]).map({True:"No prazo",False:"Atrasado"})
        a,b,c = st.columns(3)
        a.metric("Prazo médio realizado",f"{delivered['dias_real'].mean():.1f} dias" if len(delivered) else "—")
        b.metric("Prazo médio estimado",f"{delivered['dias_estimado'].mean():.1f} dias" if len(delivered) else "—")
        c.metric("Entregas no prazo",f"{(delivered['pontualidade']=='No prazo').mean()*100:.1f}%" if len(delivered) else "—")
        st.plotly_chart(chart_layout(px.histogram(delivered,x="dias_real",color="pontualidade",nbins=35,barmode="overlay",opacity=.75)),use_container_width=True)
    with tabs[6]:
        section("QUAIS CATEGORIAS LIDERAM EM RECEITA E VOLUME?")
        insight("A tabela compara faturamento, itens vendidos e pedidos por categoria. Uma categoria pode liderar em volume sem liderar em receita; avalie as três métricas para entender sua contribuição.")
        cat = sales.groupby("category",as_index=False).agg(faturamento=("price","sum"),itens=("order_item_id","count"),pedidos=("order_id","nunique")).sort_values("faturamento",ascending=False)
        st.dataframe(cat, use_container_width=True, hide_index=True)


missing = [name for name in FILES.values() if locate_file(name) is None]
if missing:
    st.info("Os arquivos do dataset ainda não estão na pasta data/raw. O aplicativo tentará baixá-los do Kaggle automaticamente.")
    if st.button("Baixar dataset do Kaggle", type="primary"):
        try:
            with st.spinner("Baixando os arquivos da Olist..."):
                download_dataset()
            st.cache_data.clear()
            st.rerun()
        except Exception as exc:
            st.error("Não foi possível baixar automaticamente. Configure as credenciais da API Kaggle conforme o README ou coloque os CSVs manualmente em data/raw/.")
            st.code(str(exc))
    st.stop()

try:
    with st.spinner("Carregando o dashboard..."):
        sales, orders, products, sellers, payments, reviews = load_data()
    detail_tabs(sales, orders, products, sellers, payments, reviews)
except Exception as exc:
    st.error("Ocorreu um erro ao preparar os dados. Confira se os CSVs originais da Olist estão completos em data/raw/.")
    st.exception(exc)
