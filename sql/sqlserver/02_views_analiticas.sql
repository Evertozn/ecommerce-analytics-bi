-- Views analiticas em T-SQL (Microsoft SQL Server) para consumo em Power BI / Spotfire

CREATE OR ALTER VIEW analytics.vw_kpis_mensais AS
WITH base_mensal AS (
    SELECT
        cal.ano,
        cal.mes,
        cal.ano_mes,
        COUNT(DISTINCT f.pedido_id) AS total_pedidos,
        COUNT(DISTINCT f.cliente_sk) AS clientes_ativos,
        SUM(CAST(f.quantidade AS INT)) AS itens_vendidos,
        CAST(SUM(f.receita_bruta) AS DECIMAL(14, 2)) AS receita_bruta,
        CAST(SUM(f.margem_bruta) AS DECIMAL(14, 2)) AS margem_bruta,
        CAST(SUM(f.valor_frete) AS DECIMAL(14, 2)) AS total_frete,
        CAST(SUM(f.receita_bruta) / NULLIF(COUNT(DISTINCT f.pedido_id), 0) AS DECIMAL(12, 2)) AS ticket_medio,
        CAST(100.0 * SUM(f.margem_bruta) / NULLIF(SUM(f.receita_bruta), 0) AS DECIMAL(6, 2)) AS margem_pct,
        CAST(100.0 * AVG(CAST(f.entregue_no_prazo AS FLOAT)) AS DECIMAL(6, 2)) AS sla_entrega_pct,
        CAST(AVG(CAST(f.nota_avaliacao AS FLOAT)) AS DECIMAL(4, 2)) AS nota_media
    FROM dw.fato_vendas f
    INNER JOIN dw.dim_calendario cal
        ON f.data_compra_sk = cal.data_sk
    WHERE f.status_pedido = 'entregue'
    GROUP BY cal.ano, cal.mes, cal.ano_mes
)
SELECT
    ano,
    mes,
    ano_mes,
    total_pedidos,
    clientes_ativos,
    itens_vendidos,
    receita_bruta,
    margem_bruta,
    total_frete,
    ticket_medio,
    margem_pct,
    sla_entrega_pct,
    nota_media,
    CAST(
        100.0 * (receita_bruta - LAG(receita_bruta) OVER (ORDER BY ano_mes))
        / NULLIF(LAG(receita_bruta) OVER (ORDER BY ano_mes), 0)
        AS DECIMAL(8, 2)
    ) AS variacao_mom_pct,
    CAST(
        SUM(receita_bruta) OVER (PARTITION BY ano ORDER BY ano_mes)
        AS DECIMAL(14, 2)
    ) AS receita_acumulada_ano,
    CAST(
        AVG(receita_bruta) OVER (
            ORDER BY ano_mes
            ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        )
        AS DECIMAL(14, 2)
    ) AS media_movel_3m
FROM base_mensal;
GO


CREATE OR ALTER VIEW analytics.vw_curva_abc_categorias AS
WITH receita_cat AS (
    SELECT
        p.categoria,
        COUNT(DISTINCT f.pedido_id) AS pedidos,
        SUM(CAST(f.quantidade AS INT)) AS unidades_vendidas,
        CAST(SUM(f.receita_bruta) AS DECIMAL(14, 2)) AS receita_bruta,
        CAST(SUM(f.margem_bruta) AS DECIMAL(14, 2)) AS margem_bruta,
        CAST(100.0 * SUM(f.margem_bruta) / NULLIF(SUM(f.receita_bruta), 0) AS DECIMAL(6, 2)) AS margem_pct
    FROM dw.fato_vendas f
    INNER JOIN dw.dim_produto p
        ON f.produto_sk = p.produto_sk
    WHERE f.status_pedido = 'entregue'
    GROUP BY p.categoria
),
acumulado AS (
    SELECT
        categoria,
        pedidos,
        unidades_vendidas,
        receita_bruta,
        margem_bruta,
        margem_pct,
        CAST(100.0 * receita_bruta / SUM(receita_bruta) OVER () AS DECIMAL(6, 2)) AS participacao_pct,
        CAST(
            100.0 * SUM(receita_bruta) OVER (
                ORDER BY receita_bruta DESC
                ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
            ) / SUM(receita_bruta) OVER ()
            AS DECIMAL(6, 2)
        ) AS participacao_acumulada_pct,
        RANK() OVER (ORDER BY receita_bruta DESC) AS ranking_receita
    FROM receita_cat
)
SELECT
    ranking_receita,
    categoria,
    pedidos,
    unidades_vendidas,
    receita_bruta,
    margem_bruta,
    margem_pct,
    participacao_pct,
    participacao_acumulada_pct,
    CASE
        WHEN participacao_acumulada_pct <= 80.0 THEN 'Classe A'
        WHEN participacao_acumulada_pct <= 95.0 THEN 'Classe B'
        ELSE 'Classe C'
    END AS classe_abc
FROM acumulado;
GO


CREATE OR ALTER VIEW analytics.vw_desempenho_logistico_uf AS
WITH pedidos_uf AS (
    SELECT
        f.pedido_id,
        c.regiao,
        c.uf,
        MAX(f.prazo_estimado_dias) AS prazo_estimado_dias,
        MAX(f.prazo_real_dias) AS prazo_real_dias,
        MAX(f.dias_atraso) AS dias_atraso,
        MAX(CAST(f.entregue_no_prazo AS TINYINT)) AS entregue_no_prazo,
        AVG(CAST(f.nota_avaliacao AS FLOAT)) AS nota_avaliacao,
        SUM(f.valor_frete) AS frete_pedido,
        SUM(f.receita_bruta) AS receita_pedido
    FROM dw.fato_vendas f
    INNER JOIN dw.dim_cliente c
        ON f.cliente_sk = c.cliente_sk
    WHERE f.status_pedido = 'entregue'
    GROUP BY f.pedido_id, c.regiao, c.uf
)
SELECT
    regiao,
    uf,
    COUNT(*) AS pedidos_entregues,
    CAST(SUM(receita_pedido) AS DECIMAL(14, 2)) AS receita_bruta,
    CAST(AVG(frete_pedido) AS DECIMAL(10, 2)) AS frete_medio,
    CAST(AVG(CAST(prazo_estimado_dias AS FLOAT)) AS DECIMAL(5, 1)) AS prazo_estimado_medio,
    CAST(AVG(CAST(prazo_real_dias AS FLOAT)) AS DECIMAL(5, 1)) AS prazo_real_medio,
    CAST(100.0 * AVG(CAST(entregue_no_prazo AS FLOAT)) AS DECIMAL(6, 2)) AS taxa_no_prazo_pct,
    CAST(100.0 * (1.0 - AVG(CAST(entregue_no_prazo AS FLOAT))) AS DECIMAL(6, 2)) AS taxa_atraso_pct,
    CAST(AVG(CASE WHEN dias_atraso > 0 THEN CAST(dias_atraso AS FLOAT) END) AS DECIMAL(5, 1)) AS media_dias_atraso_quando_atrasa,
    CAST(AVG(nota_avaliacao) AS DECIMAL(4, 2)) AS nota_media_geral,
    CAST(AVG(CASE WHEN entregue_no_prazo = 1 THEN nota_avaliacao END) AS DECIMAL(4, 2)) AS nota_media_no_prazo,
    CAST(AVG(CASE WHEN entregue_no_prazo = 0 THEN nota_avaliacao END) AS DECIMAL(4, 2)) AS nota_media_atrasado
FROM pedidos_uf
GROUP BY regiao, uf;
GO
