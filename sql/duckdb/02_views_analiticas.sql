-- Camada analitica (views) pronta para consumo por BI e analises ad-hoc
-- Considera apenas pedidos entregues nas metricas de receita liquida/realizada

CREATE SCHEMA IF NOT EXISTS analytics;

CREATE OR REPLACE VIEW analytics.vw_kpis_mensais AS
WITH base_mensal AS (
    SELECT
        cal.ano,
        cal.mes,
        cal.ano_mes,
        COUNT(DISTINCT f.pedido_id) AS total_pedidos,
        COUNT(DISTINCT f.cliente_sk) AS clientes_ativos,
        SUM(f.quantidade) AS itens_vendidos,
        ROUND(SUM(f.receita_bruta), 2) AS receita_bruta,
        ROUND(SUM(f.margem_bruta), 2) AS margem_bruta,
        ROUND(SUM(f.valor_frete), 2) AS total_frete,
        ROUND(SUM(f.receita_bruta) / NULLIF(COUNT(DISTINCT f.pedido_id), 0), 2) AS ticket_medio,
        ROUND(100.0 * SUM(f.margem_bruta) / NULLIF(SUM(f.receita_bruta), 0), 2) AS margem_pct,
        ROUND(100.0 * AVG(CAST(f.entregue_no_prazo AS DOUBLE)), 2) AS sla_entrega_pct,
        ROUND(AVG(f.nota_avaliacao), 2) AS nota_media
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
    ROUND(
        100.0 * (receita_bruta - LAG(receita_bruta) OVER (ORDER BY ano_mes))
        / NULLIF(LAG(receita_bruta) OVER (ORDER BY ano_mes), 0),
        2
    ) AS variacao_mom_pct,
    ROUND(
        SUM(receita_bruta) OVER (PARTITION BY ano ORDER BY ano_mes),
        2
    ) AS receita_acumulada_ano,
    ROUND(
        AVG(receita_bruta) OVER (
            ORDER BY ano_mes
            ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        ),
        2
    ) AS media_movel_3m
FROM base_mensal
ORDER BY ano_mes;


CREATE OR REPLACE VIEW analytics.vw_curva_abc_categorias AS
WITH receita_cat AS (
    SELECT
        p.categoria,
        COUNT(DISTINCT f.pedido_id) AS pedidos,
        SUM(f.quantidade) AS unidades_vendidas,
        ROUND(SUM(f.receita_bruta), 2) AS receita_bruta,
        ROUND(SUM(f.margem_bruta), 2) AS margem_bruta,
        ROUND(100.0 * SUM(f.margem_bruta) / NULLIF(SUM(f.receita_bruta), 0), 2) AS margem_pct
    FROM dw.fato_vendas f
    INNER JOIN dw.dim_produto p
        ON f.produto_sk = p.produto_sk
    WHERE f.status_pedido = 'entregue'
    GROUP BY p.categoria
),
acumulado AS (
    SELECT
        *,
        ROUND(100.0 * receita_bruta / SUM(receita_bruta) OVER (), 2) AS participacao_pct,
        ROUND(
            100.0 * SUM(receita_bruta) OVER (
                ORDER BY receita_bruta DESC
                ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
            ) / SUM(receita_bruta) OVER (),
            2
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
FROM acumulado
ORDER BY ranking_receita;


CREATE OR REPLACE VIEW analytics.vw_desempenho_logistico_uf AS
WITH pedidos_uf AS (
    -- Agrega no grao do pedido para nao duplicar peso de pedidos com varios itens
    SELECT
        f.pedido_id,
        c.regiao,
        c.uf,
        MAX(f.prazo_estimado_dias) AS prazo_estimado_dias,
        MAX(f.prazo_real_dias) AS prazo_real_dias,
        MAX(f.dias_atraso) AS dias_atraso,
        MAX(f.entregue_no_prazo) AS entregue_no_prazo,
        AVG(f.nota_avaliacao) AS nota_avaliacao,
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
    ROUND(SUM(receita_pedido), 2) AS receita_bruta,
    ROUND(AVG(frete_pedido), 2) AS frete_medio,
    ROUND(AVG(prazo_estimado_dias), 1) AS prazo_estimado_medio,
    ROUND(AVG(prazo_real_dias), 1) AS prazo_real_medio,
    ROUND(100.0 * AVG(CAST(entregue_no_prazo AS DOUBLE)), 2) AS taxa_no_prazo_pct,
    ROUND(100.0 * (1.0 - AVG(CAST(entregue_no_prazo AS DOUBLE))), 2) AS taxa_atraso_pct,
    ROUND(AVG(CASE WHEN dias_atraso > 0 THEN dias_atraso END), 1) AS media_dias_atraso_quando_atrasa,
    ROUND(AVG(nota_avaliacao), 2) AS nota_media_geral,
    ROUND(AVG(CASE WHEN entregue_no_prazo = 1 THEN nota_avaliacao END), 2) AS nota_media_no_prazo,
    ROUND(AVG(CASE WHEN entregue_no_prazo = 0 THEN nota_avaliacao END), 2) AS nota_media_atrasado
FROM pedidos_uf
GROUP BY regiao, uf
ORDER BY receita_bruta DESC;


CREATE OR REPLACE VIEW analytics.vw_recorrencia_clientes AS
WITH resumo_cliente AS (
    SELECT
        c.cliente_sk,
        c.regiao,
        c.uf,
        COUNT(DISTINCT f.pedido_id) AS total_pedidos,
        ROUND(SUM(f.receita_bruta), 2) AS ltv_receita,
        MIN(cal.data) AS primeira_compra,
        MAX(cal.data) AS ultima_compra
    FROM dw.fato_vendas f
    INNER JOIN dw.dim_cliente c
        ON f.cliente_sk = c.cliente_sk
    INNER JOIN dw.dim_calendario cal
        ON f.data_compra_sk = cal.data_sk
    WHERE f.status_pedido = 'entregue'
    GROUP BY c.cliente_sk, c.regiao, c.uf
)
SELECT
    CASE
        WHEN total_pedidos = 1 THEN '1 pedido (unico)'
        WHEN total_pedidos = 2 THEN '2 pedidos (recorrente)'
        ELSE '3+ pedidos (fiel)'
    END AS segmento_recorrencia,
    COUNT(*) AS qtd_clientes,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct_clientes,
    ROUND(SUM(ltv_receita), 2) AS receita_total,
    ROUND(100.0 * SUM(ltv_receita) / SUM(SUM(ltv_receita)) OVER (), 2) AS pct_receita,
    ROUND(AVG(ltv_receita), 2) AS ltv_medio
FROM resumo_cliente
GROUP BY 1
ORDER BY ltv_medio;


CREATE OR REPLACE VIEW analytics.vw_mix_pagamentos AS
WITH pedidos_pag AS (
    SELECT
        f.pedido_id,
        pg.tipo_pagamento,
        pg.parcelas,
        SUM(f.valor_total_item) AS valor_pedido
    FROM dw.fato_vendas f
    INNER JOIN dw.dim_pagamento pg
        ON f.pagamento_sk = pg.pagamento_sk
    WHERE f.status_pedido = 'entregue'
    GROUP BY f.pedido_id, pg.tipo_pagamento, pg.parcelas
)
SELECT
    tipo_pagamento,
    COUNT(*) AS total_pedidos,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS share_pedidos_pct,
    ROUND(SUM(valor_pedido), 2) AS volume_financeiro,
    ROUND(100.0 * SUM(valor_pedido) / SUM(SUM(valor_pedido)) OVER (), 2) AS share_volume_pct,
    ROUND(AVG(valor_pedido), 2) AS ticket_medio,
    ROUND(AVG(parcelas), 2) AS media_parcelas
FROM pedidos_pag
GROUP BY tipo_pagamento
ORDER BY volume_financeiro DESC;
