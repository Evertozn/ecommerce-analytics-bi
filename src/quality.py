from dataclasses import dataclass
import duckdb


@dataclass
class CheckResult:
    nome: str
    passou: bool
    detalhe: str


def executar_checagens(con: duckdb.DuckDBPyConnection) -> list[CheckResult]:
    regras = [
        (
            "Unicidade PK dim_cliente",
            "SELECT COUNT(*) - COUNT(DISTINCT cliente_sk) FROM dw.dim_cliente",
            0,
        ),
        (
            "Unicidade PK dim_produto",
            "SELECT COUNT(*) - COUNT(DISTINCT produto_sk) FROM dw.dim_produto",
            0,
        ),
        (
            "Unicidade PK fato_vendas (pedido_id + item_seq)",
            "SELECT COUNT(*) - COUNT(DISTINCT pedido_id || '-' || CAST(item_seq AS VARCHAR)) FROM dw.fato_vendas",
            0,
        ),
        (
            "Integridade FK fato_vendas -> dim_cliente",
            """
            SELECT COUNT(*) FROM dw.fato_vendas f
            LEFT JOIN dw.dim_cliente c ON f.cliente_sk = c.cliente_sk
            WHERE c.cliente_sk IS NULL
            """,
            0,
        ),
        (
            "Integridade FK fato_vendas -> dim_produto",
            """
            SELECT COUNT(*) FROM dw.fato_vendas f
            LEFT JOIN dw.dim_produto p ON f.produto_sk = p.produto_sk
            WHERE p.produto_sk IS NULL
            """,
            0,
        ),
        (
            "Integridade FK fato_vendas -> dim_calendario",
            """
            SELECT COUNT(*) FROM dw.fato_vendas f
            LEFT JOIN dw.dim_calendario d ON f.data_compra_sk = d.data_sk
            WHERE d.data_sk IS NULL
            """,
            0,
        ),
        (
            "Sem valores negativos de preco ou frete na fato_vendas",
            "SELECT COUNT(*) FROM dw.fato_vendas WHERE preco_unitario <= 0 OR valor_frete < 0",
            0,
        ),
        (
            "Sem categorias nulas na dim_produto",
            "SELECT COUNT(*) FROM dw.dim_produto WHERE categoria IS NULL OR TRIM(categoria) = ''",
            0,
        ),
        (
            "UFs padronizadas com 2 caracteres maiusculos",
            "SELECT COUNT(*) FROM dw.dim_cliente WHERE LENGTH(uf) <> 2 OR uf <> UPPER(uf)",
            0,
        ),
    ]

    resultados: list[CheckResult] = []
    for nome, query, esperado in regras:
        valor = con.execute(query).fetchone()[0]
        passou = valor == esperado
        resultados.append(
            CheckResult(
                nome=nome,
                passou=passou,
                detalhe=f"encontrado={valor}, esperado={esperado}",
            )
        )
    return resultados


def validar_qualidade(con: duckdb.DuckDBPyConnection) -> None:
    resultados = executar_checagens(con)
    falhas = [r for r in resultados if not r.passou]

    for r in resultados:
        status = "OK" if r.passou else "FALHA"
        print(f"  [{status}] {r.nome} ({r.detalhe})")

    if falhas:
        resumo = "; ".join(f"{f.nome}: {f.detalhe}" for f in falhas)
        raise RuntimeError(f"Checagem de qualidade falhou: {resumo}")
