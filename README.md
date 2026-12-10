# Olist | E-commerce Intelligence (Streamlit)

Dashboard interativo inspirado na imagem de referência enviada. Utiliza o **Brazilian E-Commerce Public Dataset by Olist**, com dados comerciais anonimizados de pedidos realizados entre 2016 e 2018.

## 1. Estrutura

```text
olist_streamlit_project/
├── app.py
├── requirements.txt
├── README.md
├── .gitignore
├── .streamlit/config.toml
└── data/raw/                 # CSVs baixados do Kaggle (não versionar)
```

## 2. Baixar os dados do Kaggle

O dataset é público, mas a API do Kaggle exige autenticação.

1. Crie/acesse sua conta em https://www.kaggle.com/.
2. Abra https://www.kaggle.com/settings e gere um token de API (arquivo `kaggle.json`).
3. No Windows, coloque o arquivo em `%USERPROFILE%\.kaggle\kaggle.json`.
4. No Linux/macOS, coloque em `~/.kaggle/kaggle.json`.
5. Instale as dependências e execute o aplicativo. Se os CSVs não existirem, o botão **Baixar dataset do Kaggle** fará o download e a extração para `data/raw/`.

Alternativamente, baixe o ZIP pela página https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce e extraia os CSVs diretamente em `data/raw/`.

O app utiliza os CSVs necessários ao dashboard. O arquivo de geolocalização também pode ser baixado, mas não é carregado: o mapa usa a UF real do cliente e coordenadas aproximadas dos centroides estaduais para evitar carregar mais de um milhão de pontos.

## 3. Executar localmente (Windows)

Abra o terminal na pasta do projeto:

```powershell
py -m venv .venv
.venv\Scripts\activate
py -m pip install -r requirements.txt
streamlit run app.py
```

## 4. Publicar no GitHub

Crie um repositório, por exemplo `olist-ecommerce-intelligence`, e envie os arquivos do projeto. **Não envie os CSVs**: a pasta `data/raw/` está no `.gitignore` porque o conjunto é grande. Cada ambiente baixa os arquivos do Kaggle na primeira execução.

```bash
git init
git add .
git commit -m "Initial Olist Streamlit dashboard"
git branch -M main
git remote add origin https://github.com/SEU_USUARIO/olist-ecommerce-intelligence.git
git push -u origin main
```

## 5. Publicar no Streamlit Community Cloud

1. Conecte o repositório GitHub ao Streamlit Community Cloud.
2. Defina `app.py` como arquivo principal.
3. Em **App settings → Secrets**, adicione:

```toml
KAGGLE_USERNAME = "seu_usuario_kaggle"
KAGGLE_KEY = "sua_chave_api_kaggle"
```

4. Reinicie o app. As credenciais ficam nos Secrets e não devem ser commitadas no GitHub.

## 6. Métricas e cuidados analíticos

- **Faturamento de itens:** soma de `price` em `olist_order_items_dataset` (não soma frete nem pagamentos).
- **Pedidos:** contagem distinta de `order_id`.
- **Clientes únicos:** contagem distinta de `customer_unique_id`.
- **Produtos vendidos:** contagem distinta de `product_id` presente nos itens vendidos no recorte.
- **Atraso:** entrega posterior à data estimada, considerando pedidos com ambas as datas preenchidas.
- Pagamentos e avaliações são agregados por pedido antes de serem relacionados, evitando multiplicar o valor de vendas por causa de relações um-para-muitos.
- O dataset é histórico (2016–2018); não representa vendas atuais.

## Fonte e licença

Kaggle: https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce  
Licença indicada na página do dataset: CC BY-NC-SA 4.0. Consulte os termos da fonte antes de redistribuir dados ou derivados.
