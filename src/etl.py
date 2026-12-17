from pathlib import Path
import duckdb
import pandas as pd

from generate_data import main as gerar_base_bruta
from quality import validar_qualidade

BASE_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "data" / "processed"
SQL_DIR = BASE_DIR / "sql" / "duckdb"
DB_PATH = BASE_DIR / "data" / "ecommerce_dw.duckdb"

TABELAS_EXPORT = [
    "dim_calendario",
    "dim_cliente",
    "dim_produto",
    "dim_pagamento",
    "fato_vendas",
]


def garantir_base_bruta() -> None:
    esperados = [
        "clientes.csv",
        "produtos.csv",
        "pedidos.csv",
        "itens_pedido.csv",
        "pagamentos.csv",
        "avaliacoes.csv",
    ]
    if any(not (RAW_DIR / arq).exists() for arq in esperados):
        print("Arquivos brutos ausentes. Gerando base inicial...")
        gerar_base_bruta()


def tratar_silver() -> dict[str, pd.DataFrame]:
    clientes = pd.read_csv(RAW_DIR / "clientes.csv", parse_dates=["data_cadastro"])
    produtos = pd.read_csv(RAW_DIR / "produtos.csv")
    pedidos = pd.read_csv(
        RAW_DIR / "pedidos.csv",
        parse_dates=["data_compra", "data_aprovacao", "data_entrega_estimada", "data_entrega_real"],
    )
    itens = pd.read_csv(RAW_DIR / "itens_pedido.csv")
    pagamentos = pd.read_csv(RAW_DIR / "pagamentos.csv")
    avaliacoes = pd.read_csv(RAW_DIR / "avaliacoes.csv", parse_dates=["data_avaliacao"])

    # Limpeza e padronizacao na camada Silver
    n_cli_bruto = len(clientes)
    clientes["cidade"] = clientes["cidade"].astype(str).str.strip().str.title()
    clientes["uf"] = clientes["uf"].astype(str).str.strip().str.upper()
    clientes["regiao"] = clientes["regiao"].astype(str).str.strip()
    clientes = clientes.drop_duplicates(subset=["cliente_id"], keep="first")

    n_prod_nulos = int(produtos["categoria"].isna().sum())
    produtos["categoria"] = produtos["categoria"].fillna("nao_informado").str.strip().str.lower()
    produtos = produtos.drop_duplicates(subset=["produto_id"], keep="first")
    produtos = produtos[produtos["preco_lista"] > 0]

    n_ped_bruto = len(pedidos)
    pedidos["status_pedido"] = pedidos["status_pedido"].astype(str).str.strip().str.lower()
    pedidos = pedidos.drop_duplicates(subset=["pedido_id"], keep="first")

    # Corrigir fretes negativos registrados por erro de integracao na origem
    n_frete_neg = int((itens["valor_frete"] < 0).sum())
    itens["valor_frete"] = itens["valor_frete"].clip(lower=0.0)
    itens = itens[itens["preco_unitario"] > 0]
    itens = itens[itens["pedido_id"].isin(pedidos["pedido_id"])]

    pagamentos["tipo_pagamento"] = pagamentos["tipo_pagamento"].astype(str).str.strip().str.lower()
    pagamentos = pagamentos[pagamentos["pedido_id"].isin(pedidos["pedido_id"])]

    avaliacoes = avaliacoes[avaliacoes["nota"].between(1, 5)]
    avaliacoes = avaliacoes[avaliacoes["pedido_id"].isin(pedidos["pedido_id"])]

    print("Resumo da limpeza (Bronze -> Silver):")
    print(f"  - Clientes duplicados removidos: {n_cli_bruto - len(clientes)}")
    print(f"  - Pedidos duplicados removidos: {n_ped_bruto - len(pedidos)}")
    print(f"  - Produtos com categoria nula preenchidos: {n_prod_nulos}")
    print(f"  - Itens com frete negativo ajustados para 0: {n_frete_neg}")

    return {
        "stg_clientes": clientes,
        "stg_produtos": produtos,
        "stg_pedidos": pedidos,
        "stg_itens_pedido": itens,
        "stg_pagamentos": pagamentos,
        "stg_avaliacoes": avaliacoes,
    }


def carregar_duckdb(tabelas_silver: dict[str, pd.DataFrame]) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect(str(DB_PATH))
    for nome, df in tabelas_silver.items():
        con.register(f"tmp_{nome}", df)
        con.execute(f"CREATE OR REPLACE TABLE {nome} AS SELECT * FROM tmp_{nome}")
        con.unregister(f"tmp_{nome}")

    for sql_file in sorted(SQL_DIR.glob("0[1-2]_*.sql")):
        print(f"Executando script SQL: {sql_file.name}")
        con.execute(sql_file.read_text(encoding="utf-8"))

    return con


def exportar_camada_gold(con: duckdb.DuckDBPyConnection) -> None:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    for tabela in TABELAS_EXPORT:
        destino = PROCESSED_DIR / f"{tabela}.csv"
        con.execute(f"COPY dw.{tabela} TO '{destino.as_posix()}' (HEADER, DELIMITER ',')")
    print(f"Tabelas dimensionais exportadas para {PROCESSED_DIR}")


def run_pipeline() -> None:
    garantir_base_bruta()
    tabelas_silver = tratar_silver()
    con = carregar_duckdb(tabelas_silver)
    try:
        print("Executando validacoes de qualidade de dados:")
        validar_qualidade(con)
        exportar_camada_gold(con)
    finally:
        con.close()


if __name__ == "__main__":
    run_pipeline()
