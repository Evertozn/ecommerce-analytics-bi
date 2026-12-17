from pathlib import Path
import sys
import duckdb
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

BASE_DIR = Path(__file__).resolve().parents[1]
DB_PATH = BASE_DIR / "data" / "ecommerce_dw.duckdb"
SRC_DIR = BASE_DIR / "src"

if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

PALETA = {
    "primaria": "#1B4965",
    "secundaria": "#2A9D8F",
    "alerta": "#E76F51",
    "neutro": "#5FA8D3",
    "destaque": "#E9C46A",
}

st.set_page_config(
    page_title="E-commerce Analytics BI",
    layout="wide",
    initial_sidebar_state="expanded",
)


@st.cache_resource
def get_connection() -> duckdb.DuckDBPyConnection:
    if not DB_PATH.exists():
        from etl import run_pipeline

        run_pipeline()
    return duckdb.connect(str(DB_PATH), read_only=True)


def carregar_dados_filtrados(
    con: duckdb.DuckDBPyConnection,
    anos: list[int],
    regioes: list[str],
    categorias: list[str],
) -> pd.DataFrame:
    query = """
        SELECT
            f.pedido_id,
            f.item_seq,
            cal.data,
            cal.ano,
            cal.mes,
            cal.ano_mes,
            c.cliente_sk,
            c.uf,
            c.regiao,
            p.categoria,
            pg.tipo_pagamento,
            pg.parcelas,
            f.status_pedido,
            f.quantidade,
            f.receita_bruta,
            f.custo_total,
            f.margem_bruta,
            f.valor_frete,
            f.valor_total_item,
            f.prazo_estimado_dias,
            f.prazo_real_dias,
            f.dias_atraso,
            f.entregue_no_prazo,
            f.nota_avaliacao
        FROM dw.fato_vendas f
        INNER JOIN dw.dim_calendario cal ON f.data_compra_sk = cal.data_sk
        INNER JOIN dw.dim_cliente c ON f.cliente_sk = c.cliente_sk
        INNER JOIN dw.dim_produto p ON f.produto_sk = p.produto_sk
        INNER JOIN dw.dim_pagamento pg ON f.pagamento_sk = pg.pagamento_sk
        WHERE cal.ano IN (SELECT UNNEST(?))
          AND c.regiao IN (SELECT UNNEST(?))
          AND p.categoria IN (SELECT UNNEST(?))
    """
    return con.execute(query, [anos, regioes, categorias]).fetchdf()


def formatar_brl(valor: float) -> str:
    return f"R$ {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def main() -> None:
    con = get_connection()

    st.title("Painel Analitico de E-commerce")
    st.caption("Modelo Star Schema (DuckDB / T-SQL) — Vendas, Margem, Curva ABC e SLA Logistico")

    anos_disp = con.execute("SELECT DISTINCT ano FROM dw.dim_calendario WHERE ano <= 2026 ORDER BY ano").fetchdf()["ano"].tolist()
    regioes_disp = con.execute("SELECT DISTINCT regiao FROM dw.dim_cliente ORDER BY regiao").fetchdf()["regiao"].tolist()
    cats_disp = con.execute("SELECT DISTINCT categoria FROM dw.dim_produto ORDER BY categoria").fetchdf()["categoria"].tolist()

    with st.sidebar:
        st.header("Filtros")
        anos_sel = st.multiselect("Ano", anos_disp, default=anos_disp)
        regioes_sel = st.multiselect("Regiao", regioes_disp, default=regioes_disp)
        cats_sel = st.multiselect("Categoria", cats_disp, default=cats_disp)

    if not anos_sel or not regioes_sel or not cats_sel:
        st.warning("Selecione pelo menos uma opcao em cada filtro para visualizar os indicadores.")
        return

    df = carregar_dados_filtrados(con, anos_sel, regioes_sel, cats_sel)
    entregues = df[df["status_pedido"] == "entregue"]

    receita = float(entregues["receita_bruta"].sum())
    margem = float(entregues["margem_bruta"].sum())
    margem_pct = (margem / receita * 100.0) if receita > 0 else 0.0
    pedidos_entregues = int(entregues["pedido_id"].nunique())
    ticket_medio = (receita / pedidos_entregues) if pedidos_entregues > 0 else 0.0

    pedidos_log = entregues.groupby("pedido_id", as_index=False).agg(
        entregue_no_prazo=("entregue_no_prazo", "max"),
        nota_avaliacao=("nota_avaliacao", "mean"),
    )
    sla_pct = float(pedidos_log["entregue_no_prazo"].mean() * 100.0) if len(pedidos_log) else 0.0
    nota_media = float(pedidos_log["nota_avaliacao"].mean()) if pedidos_log["nota_avaliacao"].notna().any() else 0.0

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Receita Bruta", formatar_brl(receita))
    c2.metric("Margem Bruta", f"{margem_pct:.1f}%", delta=formatar_brl(margem), delta_color="off")
    c3.metric("Pedidos Entregues", f"{pedidos_entregues:,}".replace(",", "."))
    c4.metric("Ticket Medio", formatar_brl(ticket_medio))
    c5.metric("SLA No Prazo", f"{sla_pct:.1f}%", delta=f"Nota {nota_media:.2f}/5", delta_color="off")

    aba_exec, aba_abc, aba_log = st.tabs(
        ["Visao Executiva", "Categorias e Pagamentos", "Logistica e Satisfacao"]
    )

    with aba_exec:
        mensal = (
            entregues.groupby("ano_mes", as_index=False)
            .agg(
                receita_bruta=("receita_bruta", "sum"),
                pedidos=("pedido_id", "nunique"),
            )
            .sort_values("ano_mes")
        )
        mensal["media_movel_3m"] = mensal["receita_bruta"].rolling(3, min_periods=1).mean()

        fig_mensal = go.Figure()
        fig_mensal.add_trace(
            go.Bar(
                x=mensal["ano_mes"],
                y=mensal["receita_bruta"],
                name="Receita Mensal",
                marker_color=PALETA["primaria"],
            )
        )
        fig_mensal.add_trace(
            go.Scatter(
                x=mensal["ano_mes"],
                y=mensal["media_movel_3m"],
                name="Media Movel (3M)",
                line=dict(color=PALETA["alerta"], width=2.5),
            )
        )
        fig_mensal.update_layout(
            title="Evolucao Mensal da Receita Bruta e Media Movel 3M",
            xaxis_title="Mes",
            yaxis_title="Receita (R$)",
            hovermode="x unified",
            height=400,
        )
        st.plotly_chart(fig_mensal, use_container_width=True)

        col_e1, col_e2 = st.columns(2)
        with col_e1:
            por_regiao = (
                entregues.groupby("regiao", as_index=False)["receita_bruta"]
                .sum()
                .sort_values("receita_bruta", ascending=True)
            )
            fig_reg = px.bar(
                por_regiao,
                x="receita_bruta",
                y="regiao",
                orientation="h",
                title="Receita Bruta por Regiao",
                color_discrete_sequence=[PALETA["secundaria"]],
            )
            fig_reg.update_layout(xaxis_title="Receita (R$)", yaxis_title="")
            st.plotly_chart(fig_reg, use_container_width=True)

        with col_e2:
            rec_cli = entregues.groupby("cliente_sk", as_index=False).agg(
                pedidos=("pedido_id", "nunique"),
                receita=("receita_bruta", "sum"),
            )
            rec_cli["faixa"] = pd.cut(
                rec_cli["pedidos"],
                bins=[0, 1, 2, 1000],
                labels=["1 pedido", "2 pedidos", "3+ pedidos"],
            )
            rec_resumo = rec_cli.groupby("faixa", observed=False, as_index=False).agg(
                clientes=("cliente_sk", "count"),
                receita=("receita", "sum"),
            )
            fig_rec = px.bar(
                rec_resumo,
                x="faixa",
                y="receita",
                text_auto=".2s",
                title="Receita por Recorrencia de Clientes",
                color="faixa",
                color_discrete_sequence=[PALETA["neutro"], PALETA["secundaria"], PALETA["primaria"]],
            )
            fig_rec.update_layout(showlegend=False, xaxis_title="", yaxis_title="Receita (R$)")
            st.plotly_chart(fig_rec, use_container_width=True)

    with aba_abc:
        abc = (
            entregues.groupby("categoria", as_index=False)
            .agg(
                receita_bruta=("receita_bruta", "sum"),
                margem_bruta=("margem_bruta", "sum"),
                pedidos=("pedido_id", "nunique"),
            )
            .sort_values("receita_bruta", ascending=False)
        )
        abc["acum_pct"] = abc["receita_bruta"].cumsum() / abc["receita_bruta"].sum() * 100.0
        abc["classe_abc"] = abc["acum_pct"].apply(
            lambda x: "Classe A" if x <= 80 else ("Classe B" if x <= 95 else "Classe C")
        )

        fig_abc = go.Figure()
        fig_abc.add_trace(
            go.Bar(
                x=abc["categoria"],
                y=abc["receita_bruta"],
                name="Receita Bruta",
                marker_color=PALETA["primaria"],
            )
        )
        fig_abc.add_trace(
            go.Scatter(
                x=abc["categoria"],
                y=abc["acum_pct"],
                name="% Acumulado",
                yaxis="y2",
                mode="lines+markers",
                line=dict(color=PALETA["alerta"], width=2.5),
            )
        )
        fig_abc.update_layout(
            title="Curva ABC de Categorias (Pareto de Receita)",
            yaxis=dict(title="Receita (R$)"),
            yaxis2=dict(title="% Acumulado", overlaying="y", side="right", range=[0, 105]),
            height=420,
        )
        st.plotly_chart(fig_abc, use_container_width=True)

        col_p1, col_p2 = st.columns(2)
        with col_p1:
            pag = (
                entregues.groupby(["pedido_id", "tipo_pagamento"], as_index=False)["valor_total_item"]
                .sum()
                .groupby("tipo_pagamento", as_index=False)
                .agg(pedidos=("pedido_id", "count"), volume=("valor_total_item", "sum"))
                .sort_values("volume", ascending=False)
            )
            fig_pag = px.pie(
                pag,
                names="tipo_pagamento",
                values="volume",
                hole=0.45,
                title="Participacao no Volume por Meio de Pagamento",
                color_discrete_sequence=[PALETA["primaria"], PALETA["secundaria"], PALETA["destaque"], PALETA["neutro"]],
            )
            st.plotly_chart(fig_pag, use_container_width=True)

        with col_p2:
            st.subheader("Tabela Curva ABC")
            tabela_abc = abc[["categoria", "pedidos", "receita_bruta", "acum_pct", "classe_abc"]].copy()
            tabela_abc["receita_bruta"] = tabela_abc["receita_bruta"].map(formatar_brl)
            tabela_abc["acum_pct"] = tabela_abc["acum_pct"].map(lambda v: f"{v:.1f}%")
            st.dataframe(tabela_abc, use_container_width=True, hide_index=True)

    with aba_log:
        ped_uf = entregues.groupby(["pedido_id", "regiao", "uf"], as_index=False).agg(
            entregue_no_prazo=("entregue_no_prazo", "max"),
            prazo_real=("prazo_real_dias", "max"),
            nota=("nota_avaliacao", "mean"),
        )
        uf_stats = (
            ped_uf.groupby(["regiao", "uf"], as_index=False)
            .agg(
                pedidos=("pedido_id", "count"),
                taxa_atraso_pct=("entregue_no_prazo", lambda s: (1 - s.mean()) * 100.0),
                prazo_medio=("prazo_real", "mean"),
                nota_media=("nota", "mean"),
            )
            .sort_values("taxa_atraso_pct", ascending=False)
        )

        col_l1, col_l2 = st.columns([3, 2])
        with col_l1:
            fig_uf = px.bar(
                uf_stats.head(12),
                x="uf",
                y="taxa_atraso_pct",
                color="regiao",
                title="Taxa de Atraso Logistico por UF (%)",
                color_discrete_sequence=[PALETA["alerta"], PALETA["destaque"], PALETA["neutro"], PALETA["primaria"], PALETA["secundaria"]],
            )
            fig_uf.update_layout(xaxis_title="UF", yaxis_title="Pedidos Atrasados (%)")
            st.plotly_chart(fig_uf, use_container_width=True)

        with col_l2:
            impacto = (
                ped_uf.dropna(subset=["nota"])
                .assign(status_entrega=lambda d: d["entregue_no_prazo"].map({1: "No prazo", 0: "Atrasado"}))
                .groupby("status_entrega", as_index=False)
                .agg(nota_media=("nota", "mean"), pedidos=("pedido_id", "count"))
            )
            fig_imp = px.bar(
                impacto,
                x="status_entrega",
                y="nota_media",
                text_auto=".2f",
                color="status_entrega",
                title="Impacto do Atraso na Nota Media",
                color_discrete_map={"No prazo": PALETA["secundaria"], "Atrasado": PALETA["alerta"]},
            )
            fig_imp.update_layout(yaxis=dict(range=[0, 5.2]), showlegend=False, xaxis_title="", yaxis_title="Nota (1 a 5)")
            st.plotly_chart(fig_imp, use_container_width=True)

        st.subheader("Indicadores Logisticos por Estado")
        uf_show = uf_stats.copy()
        uf_show["taxa_atraso_pct"] = uf_show["taxa_atraso_pct"].map(lambda v: f"{v:.1f}%")
        uf_show["prazo_medio"] = uf_show["prazo_medio"].map(lambda v: f"{v:.1f} dias")
        uf_show["nota_media"] = uf_show["nota_media"].map(lambda v: f"{v:.2f}")
        st.dataframe(uf_show, use_container_width=True, hide_index=True)


if __name__ == "__main__":
    main()
