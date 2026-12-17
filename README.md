# E-commerce Analytics BI

Pipeline analitico ponta a ponta para monitoramento de vendas, margem, recorrencia de clientes e SLA logistico de um e-commerce brasileiro. O projeto organiza dados operacionais brutos em um modelo dimensional (**Star Schema**), aplica validacoes automaticas de qualidade, disponibiliza views analiticas em **SQL (DuckDB e T-SQL / Microsoft SQL Server)** e entrega consumo pronto tanto em **Streamlit** quanto no **Power BI**.

## Contexto e objetivo de negocio

Em operacoes de e-commerce, dados de pedidos, itens, pagamentos, clientes e avaliacoes ficam espalhados em tabelas transacionais com inconsistencias comuns (duplicidades, categorias ausentes, grafias fora de padrao e fretes invalidos). O projeto resolve esse fluxo em tres camadas (**Bronze -> Silver -> Gold**) para responder perguntas praticas de negocio:

- Qual a evolucao mensal de receita, margem bruta e ticket medio, descontando pedidos cancelados?
- Quais categorias concentram ~80% do faturamento (Curva ABC)?
- Como o atraso na entrega impacta diretamente a nota de satisfacao do cliente por estado e regiao?
- Quanto da receita vem de clientes recorrentes em relacao a compradores de pedido unico?
- Qual o peso de cada meio de pagamento (Cartao de Credito, Pix, Boleto, Debito) e do parcelamento?

## Arquitetura do pipeline

```mermaid
flowchart LR
    A[CSVs Brutos<br/>Camada Bronze] --> B[Limpeza e Padronizacao<br/>Python / Pandas<br/>Camada Silver]
    B --> C[Modelagem Dimensional<br/>Star Schema<br/>DuckDB / SQL Server]
    C --> D[Checagens de Qualidade<br/>PKs, FKs e Dominios]
    D --> E[Views Analiticas<br/>CTEs e Window Functions]
    E --> F[Dashboard Streamlit]
    E --> G[Power BI<br/>CSVs Gold + DAX]
```

## Modelo dimensional (Star Schema)

Grao da tabela fato (`dw.fato_vendas`): **1 linha por item de pedido** (`pedido_id` + `item_seq`), com `pedido_id` preservado como dimensao degenerada para calculos de pedidos distintos e ticket medio.

```mermaid
erDiagram
    dw_dim_calendario ||--o{ dw_fato_vendas : "data_compra_sk"
    dw_dim_cliente ||--o{ dw_fato_vendas : "cliente_sk"
    dw_dim_produto ||--o{ dw_fato_vendas : "produto_sk"
    dw_dim_pagamento ||--o{ dw_fato_vendas : "pagamento_sk"

    dw_fato_vendas {
        bigint venda_sk PK
        varchar pedido_id
        smallint item_seq
        int data_compra_sk FK
        int data_entrega_sk FK
        int cliente_sk FK
        int produto_sk FK
        int pagamento_sk FK
        varchar status_pedido
        decimal receita_bruta
        decimal margem_bruta
        decimal valor_frete
        bit entregue_no_prazo
        decimal nota_avaliacao
    }

    dw_dim_calendario {
        int data_sk PK
        date data
        smallint ano
        tinyint mes
        char ano_mes
    }

    dw_dim_cliente {
        int cliente_sk PK
        varchar cliente_id
        nvarchar cidade
        char uf
        nvarchar regiao
    }

    dw_dim_produto {
        int produto_sk PK
        varchar produto_id
        nvarchar categoria
        decimal preco_lista
        decimal custo_unitario
    }

    dw_dim_pagamento {
        int pagamento_sk PK
        varchar tipo_pagamento
        tinyint parcelas
        nvarchar faixa_parcelamento
    }
```

## Principais achados da analise

Os dados cobrem **35.000 pedidos** (47.471 itens) entre janeiro de 2024 e novembro de 2026, gerados de forma deterministica (`src/generate_data.py`) com anomalias propositais na camada bruta para exercitar o ETL:

- **Limpeza automatizada (Bronze -> Silver):** remocao de 80 clientes duplicados e 45 pedidos duplicados, preenchimento de 28 categorias nulas como `nao_informado`, padronizacao de UFs/cidades e correcao de 25 fretes negativos.
- **Volume realizado:** 31.908 pedidos entregues, receita bruta de **R$ 10,75 milhoes** e margem bruta de **R$ 4,24 milhoes (~39,4%)**, com picos sazonais claros em maio e novembro.
- **Impacto do atraso na satisfacao:** pedidos entregues no prazo registram nota media de **4,38** (apenas **4,74%** de notas detratoras 1-2), enquanto pedidos atrasados caem para **2,07** (**70,13%** de notas detratoras).
- **Disparidade regional no SLA:** Sudeste e Sul operam acima de **91% de entregas no prazo**, enquanto estados do Norte e Nordeste (como BA, CE, MA e AM) registram taxas de atraso entre **22% e 26%**.
- **Concentracao de receita (Recorrencia e ABC):** clientes fieis (3+ pedidos) representam **23,7%** da base ativa, mas respondem por **50,0%** da receita total (LTV medio de R$ 1.457,88 contra R$ 336,13 de compra unica). As 6 maiores categorias (`eletrodomesticos`, `informatica_acessorios`, `moveis_decoracao`, `telefonia`, `cama_mesa_banho` e `beleza_saude`) concentram **78,0%** do faturamento (Classe A).
- **Meios de pagamento:** cartao de credito lidera com **53,5%** dos pedidos (media de 4,1 parcelas), seguido por **Pix com 31,5%**, boleto (9,1%) e debito (6,0%).

### Visualizacoes geradas

![Evolucao Mensal da Receita Bruta](docs/evolucao_receita.png)

![Curva ABC de Categorias e Taxa de Atraso por UF](docs/curva_abc_logistica.png)

## Estrutura do repositorio

```text
ecommerce-analytics-bi/
├── app/
│   └── dashboard.py              # Painel interativo em Streamlit + Plotly
├── data/
│   ├── raw/                      # CSVs brutos (gerados localmente)
│   └── processed/                # Tabelas Star Schema exportadas para Power BI
├── docs/                         # Graficos exportados para documentacao
├── powerbi/
│   ├── guia_modelo.md            # Configuracao de relacionamentos 1:N no Power BI
│   ├── medidas_dax.dax           # Medidas DAX (receita, MoM, YTD, SLA, ABC)
│   └── tema_powerbi.json         # Tema visual JSON
├── sql/
│   ├── duckdb/
│   │   ├── 01_star_schema.sql
│   │   ├── 02_views_analiticas.sql
│   │   └── 03_perguntas_negocio.sql
│   └── sqlserver/
│       ├── 01_ddl_star_schema.sql   # DDL T-SQL com PKs, FKs e indices analiticos
│       └── 02_views_analiticas.sql  # Views T-SQL para SQL Server
├── src/
│   ├── generate_data.py          # Gerador deterministico da base bruta
│   ├── etl.py                    # Pipeline Bronze -> Silver -> Gold
│   └── quality.py                # 9 checagens automaticas de integridade
└── tests/
    └── test_pipeline.py          # Testes automatizados com pytest
```

## Como executar localmente

Requisitos: Python 3.10+.

```bash
git clone https://github.com/Evertozn/ecommerce-analytics-bi.git
cd ecommerce-analytics-bi

python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

1. **Rodar o pipeline ETL e as validacoes de qualidade:**

```bash
python src/etl.py
```

O comando gera a base bruta (caso ainda nao exista), executa a limpeza, cria o banco `data/ecommerce_dw.duckdb` com o Star Schema e as 5 views analiticas, valida as 9 regras de integridade e exporta os CSVs da camada Gold para `data/processed/`.

2. **Executar os testes automatizados:**

```bash
pytest -v
```

3. **Abrir o dashboard interativo em Streamlit:**

```bash
streamlit run app/dashboard.py
```

4. **Usar no Microsoft SQL Server e Power BI:**
   - Execute `sql/sqlserver/01_ddl_star_schema.sql` e `sql/sqlserver/02_views_analiticas.sql` em uma instancia SQL Server.
   - Para montar o relatorio no Power BI Desktop usando os CSVs exportados em `data/processed/`, siga o roteiro em [powerbi/guia_modelo.md](powerbi/guia_modelo.md) e importe as medidas de [powerbi/medidas_dax.dax](powerbi/medidas_dax.dax).

## Stack utilizada

- **SQL:** T-SQL (Microsoft SQL Server) e DuckDB (CTEs, Window Functions `LAG`, `RANK`, `SUM/AVG OVER`, modelagem Star Schema)
- **Python:** Pandas, DuckDB, Pytest
- **BI e Visualizacao:** Power BI (DAX e modelagem dimensional), Streamlit e Plotly
