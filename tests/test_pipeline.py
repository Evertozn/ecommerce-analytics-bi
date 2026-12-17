from pathlib import Path
import sys
import duckdb

BASE_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = BASE_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from etl import DB_PATH, PROCESSED_DIR, TABELAS_EXPORT, run_pipeline
from quality import executar_checagens


def test_pipeline_executa_e_passa_checagens_qualidade():
    run_pipeline()
    assert DB_PATH.exists()

    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        resultados = executar_checagens(con)
        falhas = [r for r in resultados if not r.passou]
        assert not falhas, f"Falhas de qualidade encontradas: {falhas}"
    finally:
        con.close()


def test_exports_powerbi_gerados():
    for tabela in TABELAS_EXPORT:
        caminho = PROCESSED_DIR / f"{tabela}.csv"
        assert caminho.exists(), f"Arquivo ausente: {caminho}"
        assert caminho.stat().st_size > 0


def test_views_analiticas_retornam_dados_consistentes():
    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        kpis = con.execute("SELECT * FROM analytics.vw_kpis_mensais").fetchdf()
        assert len(kpis) == 35
        assert (kpis["receita_bruta"] > 0).all()
        assert kpis["variacao_mom_pct"].iloc[1:].notna().all()

        abc = con.execute("SELECT * FROM analytics.vw_curva_abc_categorias").fetchdf()
        assert abs(abc["participacao_pct"].sum() - 100.0) < 0.2
        assert "Classe A" in set(abc["classe_abc"])

        logistica = con.execute("SELECT * FROM analytics.vw_desempenho_logistico_uf").fetchdf()
        assert len(logistica) >= 15
        assert (logistica["nota_media_no_prazo"] > logistica["nota_media_atrasado"]).all()

        recorrencia = con.execute("SELECT * FROM analytics.vw_recorrencia_clientes").fetchdf()
        assert len(recorrencia) == 3
        assert abs(recorrencia["pct_receita"].sum() - 100.0) < 0.2

        pagamentos = con.execute("SELECT * FROM analytics.vw_mix_pagamentos").fetchdf()
        assert {"cartao_credito", "pix", "boleto", "cartao_debito"}.issubset(
            set(pagamentos["tipo_pagamento"])
        )
    finally:
        con.close()
