from pathlib import Path
import numpy as np
import pandas as pd

SEED = 42
RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "raw"

ESTADOS = [
    ("SP", "Sudeste", "Sao Paulo", 0.34, 4, 18.0),
    ("RJ", "Sudeste", "Rio de Janeiro", 0.13, 5, 21.0),
    ("MG", "Sudeste", "Belo Horizonte", 0.11, 6, 22.0),
    ("ES", "Sudeste", "Vitoria", 0.02, 6, 23.0),
    ("PR", "Sul", "Curitiba", 0.06, 6, 23.0),
    ("RS", "Sul", "Porto Alegre", 0.06, 7, 25.0),
    ("SC", "Sul", "Florianopolis", 0.05, 6, 24.0),
    ("BA", "Nordeste", "Salvador", 0.05, 11, 34.0),
    ("PE", "Nordeste", "Recife", 0.03, 12, 36.0),
    ("CE", "Nordeste", "Fortaleza", 0.03, 13, 38.0),
    ("RN", "Nordeste", "Natal", 0.01, 13, 39.0),
    ("PB", "Nordeste", "Joao Pessoa", 0.01, 13, 38.0),
    ("MA", "Nordeste", "Sao Luis", 0.01, 14, 41.0),
    ("DF", "Centro-Oeste", "Brasilia", 0.03, 7, 26.0),
    ("GO", "Centro-Oeste", "Goiania", 0.02, 8, 27.0),
    ("MT", "Centro-Oeste", "Cuiaba", 0.01, 10, 33.0),
    ("MS", "Centro-Oeste", "Campo Grande", 0.01, 9, 31.0),
    ("PA", "Norte", "Belem", 0.01, 15, 45.0),
    ("AM", "Norte", "Manaus", 0.01, 17, 52.0),
]

CATEGORIAS = [
    ("informatica_acessorios", 0.16, 240.0, 120.0),
    ("beleza_saude", 0.14, 115.0, 55.0),
    ("cama_mesa_banho", 0.13, 145.0, 65.0),
    ("eletrodomesticos", 0.10, 480.0, 210.0),
    ("esporte_lazer", 0.10, 165.0, 80.0),
    ("moveis_decoracao", 0.10, 310.0, 150.0),
    ("telefonia", 0.09, 390.0, 190.0),
    ("relogios_presentes", 0.07, 210.0, 95.0),
    ("automotivo", 0.06, 180.0, 85.0),
    ("brinquedos", 0.05, 95.0, 45.0),
]


def gerar_clientes(rng: np.random.Generator, n_clientes: int = 24000) -> pd.DataFrame:
    probs = np.array([e[3] for e in ESTADOS])
    probs = probs / probs.sum()
    idx = rng.choice(len(ESTADOS), size=n_clientes, p=probs)

    ufs = [ESTADOS[i][0] for i in idx]
    regioes = [ESTADOS[i][1] for i in idx]
    cidades = [ESTADOS[i][2] for i in idx]

    df = pd.DataFrame(
        {
            "cliente_id": [f"CLI-{i:06d}" for i in range(1, n_clientes + 1)],
            "cidade": cidades,
            "uf": ufs,
            "regiao": regioes,
            "data_cadastro": pd.to_datetime("2023-06-01")
            + pd.to_timedelta(rng.integers(0, 950, size=n_clientes), unit="D"),
        }
    )

    # Insercao proposital de inconsistencias comuns em bases operacionais
    ruido_idx = rng.choice(df.index, size=350, replace=False)
    df.loc[ruido_idx[:150], "cidade"] = "  " + df.loc[ruido_idx[:150], "cidade"].str.lower() + " "
    df.loc[ruido_idx[150:280], "uf"] = df.loc[ruido_idx[150:280], "uf"].str.lower()

    duplicados = df.sample(80, random_state=SEED)
    return pd.concat([df, duplicados], ignore_index=True)


def gerar_produtos(rng: np.random.Generator, n_produtos: int = 1200) -> pd.DataFrame:
    probs = np.array([c[1] for c in CATEGORIAS])
    probs = probs / probs.sum()
    idx = rng.choice(len(CATEGORIAS), size=n_produtos, p=probs)

    categorias = [CATEGORIAS[i][0] for i in idx]
    precos = [
        round(float(max(19.9, rng.normal(CATEGORIAS[i][2], CATEGORIAS[i][3]))), 2)
        for i in idx
    ]
    pesos = rng.integers(150, 9500, size=n_produtos)

    df = pd.DataFrame(
        {
            "produto_id": [f"PRD-{i:05d}" for i in range(1, n_produtos + 1)],
            "categoria": categorias,
            "preco_lista": precos,
            "peso_gramas": pesos,
            "custo_unitario": np.round(np.array(precos) * rng.uniform(0.45, 0.72, size=n_produtos), 2),
        }
    )

    nulos_cat = rng.choice(df.index, size=28, replace=False)
    df.loc[nulos_cat, "categoria"] = None
    return df


def gerar_datas_pedidos(rng: np.random.Generator, n_pedidos: int) -> pd.DatetimeIndex:
    dias = pd.date_range("2024-01-01", "2026-11-30", freq="D")
    pesos = np.ones(len(dias), dtype=float)

    # Crescimento organico ao longo do tempo e picos sazonais (Dia das Maes, Black Friday, Natal)
    crescimento = np.linspace(0.80, 1.35, len(dias))
    pesos *= crescimento
    pesos[dias.month == 5] *= 1.18
    pesos[dias.month == 11] *= 1.48
    pesos[dias.month == 12] *= 1.25
    pesos[(dias.month == 1) | (dias.month == 2)] *= 0.88

    pesos /= pesos.sum()
    datas_escolhidas = rng.choice(dias, size=n_pedidos, p=pesos)
    horas = pd.to_timedelta(rng.integers(0, 86400, size=n_pedidos), unit="s")
    return pd.to_datetime(datas_escolhidas) + horas


def gerar_pedidos_e_relacionados(
    rng: np.random.Generator,
    clientes: pd.DataFrame,
    produtos: pd.DataFrame,
    n_pedidos: int = 35000,
):
    clientes_limpos = clientes.drop_duplicates(subset=["cliente_id"]).copy()
    clientes_limpos["uf_norm"] = clientes_limpos["uf"].str.strip().str.upper()

    mapa_prazo = {e[0]: e[4] for e in ESTADOS}
    mapa_frete = {e[0]: e[5] for e in ESTADOS}

    # Distribuicao desigual para simular clientes recorrentes
    pesos_cli = rng.pareto(2.8, size=len(clientes_limpos)) + 0.4
    pesos_cli /= pesos_cli.sum()
    cli_escolhidos = clientes_limpos.iloc[
        rng.choice(len(clientes_limpos), size=n_pedidos, p=pesos_cli)
    ].reset_index(drop=True)

    datas_compra = gerar_datas_pedidos(rng, n_pedidos)
    status_opts = ["entregue", "cancelado", "em_transito", "indisponivel"]
    status = rng.choice(status_opts, size=n_pedidos, p=[0.915, 0.045, 0.025, 0.015])

    prazo_base = cli_escolhidos["uf_norm"].map(mapa_prazo).to_numpy()
    dias_estimados = prazo_base + rng.integers(2, 6, size=n_pedidos)
    data_estimada = datas_compra + pd.to_timedelta(dias_estimados, unit="D")

    # Regioes Norte e Nordeste tem probabilidade maior de atraso logistico
    eh_longa_dist = cli_escolhidos["regiao"].isin(["Norte", "Nordeste"]).to_numpy()
    prob_atraso = np.where(eh_longa_dist, 0.24, 0.08)
    atrasou = rng.random(n_pedidos) < prob_atraso

    desvio_dias = np.where(
        atrasou,
        rng.integers(1, 12, size=n_pedidos),
        -rng.integers(0, 4, size=n_pedidos),
    )
    dias_reais = np.maximum(1, dias_estimados + desvio_dias)
    data_entrega = pd.Series(datas_compra + pd.to_timedelta(dias_reais, unit="D"))
    data_entrega = data_entrega.where(status == "entregue", pd.NaT)

    data_aprovacao = pd.Series(datas_compra + pd.to_timedelta(rng.integers(1, 36, size=n_pedidos), unit="h"))
    data_aprovacao = data_aprovacao.where(status != "indisponivel", pd.NaT)

    pedido_ids = [f"PED-{i:07d}" for i in range(1, n_pedidos + 1)]
    pedidos = pd.DataFrame(
        {
            "pedido_id": pedido_ids,
            "cliente_id": cli_escolhidos["cliente_id"].to_numpy(),
            "status_pedido": status,
            "data_compra": datas_compra,
            "data_aprovacao": data_aprovacao,
            "data_entrega_estimada": data_estimada.normalize(),
            "data_entrega_real": data_entrega,
        }
    )

    # Itens por pedido (1 a 4 itens)
    qtd_itens = rng.choice([1, 2, 3, 4], size=n_pedidos, p=[0.74, 0.18, 0.06, 0.02])
    total_linhas = int(qtd_itens.sum())
    prod_idx = rng.integers(0, len(produtos), size=total_linhas)
    prod_sel = produtos.iloc[prod_idx].reset_index(drop=True)

    rep_pedido_ids = np.repeat(pedido_ids, qtd_itens)
    rep_ufs = np.repeat(cli_escolhidos["uf_norm"].to_numpy(), qtd_itens)
    seq_item = np.concatenate([np.arange(1, q + 1) for q in qtd_itens])

    desconto = rng.choice([1.0, 0.95, 0.90, 0.85], size=total_linhas, p=[0.65, 0.18, 0.12, 0.05])
    preco_venda = np.round(prod_sel["preco_lista"].to_numpy() * desconto, 2)
    frete_base = pd.Series(rep_ufs).map(mapa_frete).to_numpy()
    valor_frete = np.round(frete_base * rng.uniform(0.75, 1.45, size=total_linhas), 2)

    itens = pd.DataFrame(
        {
            "pedido_id": rep_pedido_ids,
            "item_seq": seq_item,
            "produto_id": prod_sel["produto_id"].to_numpy(),
            "quantidade": rng.choice([1, 2], size=total_linhas, p=[0.91, 0.09]),
            "preco_unitario": preco_venda,
            "valor_frete": valor_frete,
        }
    )

    # Alguns registros anomalos de frete negativo/nulo para o ETL tratar
    idx_anom = rng.choice(itens.index, size=25, replace=False)
    itens.loc[idx_anom, "valor_frete"] = -5.0

    # Pagamentos consolidados por pedido
    totais_pedido = (
        itens.assign(total_linha=itens["preco_unitario"] * itens["quantidade"] + np.maximum(itens["valor_frete"], 0))
        .groupby("pedido_id", sort=False)["total_linha"]
        .sum()
        .reindex(pedido_ids)
        .to_numpy()
    )

    meios = rng.choice(
        ["cartao_credito", "pix", "boleto", "cartao_debito"],
        size=n_pedidos,
        p=[0.54, 0.31, 0.09, 0.06],
    )
    parcelas = np.where(
        meios == "cartao_credito",
        rng.choice([1, 2, 3, 4, 6, 10, 12], size=n_pedidos, p=[0.22, 0.18, 0.18, 0.14, 0.12, 0.10, 0.06]),
        1,
    )

    pagamentos = pd.DataFrame(
        {
            "pedido_id": pedido_ids,
            "sequencia_pagamento": 1,
            "tipo_pagamento": meios,
            "parcelas": parcelas,
            "valor_pagamento": np.round(totais_pedido, 2),
        }
    )

    # Avaliacoes fortemente influenciadas pelo atraso na entrega
    entregues_mask = status == "entregue"
    respondeu = entregues_mask & (rng.random(n_pedidos) < 0.88)
    idx_aval = np.where(respondeu)[0]

    notas = []
    for i in idx_aval:
        if atrasou[i]:
            nota = int(rng.choice([1, 2, 3, 4, 5], p=[0.42, 0.28, 0.16, 0.09, 0.05]))
        else:
            nota = int(rng.choice([1, 2, 3, 4, 5], p=[0.02, 0.03, 0.09, 0.28, 0.58]))
        notas.append(nota)

    datas_aval = pedidos.loc[idx_aval, "data_entrega_real"] + pd.to_timedelta(
        rng.integers(1, 8, size=len(idx_aval)), unit="D"
    )
    avaliacoes = pd.DataFrame(
        {
            "avaliacao_id": [f"AVL-{i:07d}" for i in range(1, len(idx_aval) + 1)],
            "pedido_id": pedidos.loc[idx_aval, "pedido_id"].to_numpy(),
            "nota": notas,
            "data_avaliacao": datas_aval.to_numpy(),
        }
    )

    # Duplicidade pontual em pedidos brutos
    pedidos = pd.concat([pedidos, pedidos.sample(45, random_state=SEED)], ignore_index=True)

    return pedidos, itens, pagamentos, avaliacoes


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEED)

    clientes = gerar_clientes(rng)
    produtos = gerar_produtos(rng)
    pedidos, itens, pagamentos, avaliacoes = gerar_pedidos_e_relacionados(rng, clientes, produtos)

    clientes.to_csv(RAW_DIR / "clientes.csv", index=False)
    produtos.to_csv(RAW_DIR / "produtos.csv", index=False)
    pedidos.to_csv(RAW_DIR / "pedidos.csv", index=False)
    itens.to_csv(RAW_DIR / "itens_pedido.csv", index=False)
    pagamentos.to_csv(RAW_DIR / "pagamentos.csv", index=False)
    avaliacoes.to_csv(RAW_DIR / "avaliacoes.csv", index=False)

    print(
        f"Base bruta gerada em {RAW_DIR}: "
        f"{len(pedidos)} pedidos, {len(itens)} itens, {len(clientes)} clientes, {len(produtos)} produtos."
    )


if __name__ == "__main__":
    main()
