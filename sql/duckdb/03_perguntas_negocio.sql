-- Consultas de negocio sobre a camada analytics / dw

-- 1. Impacto do atraso na entrega sobre a nota de satisfacao do cliente
SELECT
    CASE WHEN entregue_no_prazo = 1 THEN 'No prazo' ELSE 'Atrasado' END AS status_entrega,
    COUNT(DISTINCT pedido_id) AS pedidos_avaliados,
    ROUND(AVG(nota_avaliacao), 2) AS nota_media,
    ROUND(100.0 * SUM(CASE WHEN nota_avaliacao <= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS pct_notas_detratoras
FROM (
    SELECT pedido_id, MAX(entregue_no_prazo) AS entregue_no_prazo, AVG(nota_avaliacao) AS nota_avaliacao
    FROM dw.fato_vendas
    WHERE status_pedido = 'entregue' AND nota_avaliacao IS NOT NULL
    GROUP BY pedido_id
) t
GROUP BY 1;

-- 2. Top 5 estados com maior taxa de atraso logistico
SELECT
    uf,
    regiao,
    pedidos_entregues,
    taxa_atraso_pct,
    prazo_real_medio,
    nota_media_geral
FROM analytics.vw_desempenho_logistico_uf
ORDER BY taxa_atraso_pct DESC
LIMIT 5;

-- 3. Categorias responsaveis por ~80% do faturamento (Classe A da Curva ABC)
SELECT
    ranking_receita,
    categoria,
    receita_bruta,
    margem_pct,
    participacao_pct,
    participacao_acumulada_pct,
    classe_abc
FROM analytics.vw_curva_abc_categorias
ORDER BY ranking_receita;

-- 4. Evolucao anual de receita, pedidos e ticket medio
SELECT
    ano,
    SUM(total_pedidos) AS pedidos,
    ROUND(SUM(receita_bruta), 2) AS receita_anual,
    ROUND(SUM(receita_bruta) / NULLIF(SUM(total_pedidos), 0), 2) AS ticket_medio,
    ROUND(AVG(sla_entrega_pct), 2) AS sla_medio_pct
FROM analytics.vw_kpis_mensais
GROUP BY ano
ORDER BY ano;

-- 5. Taxa de cancelamento por categoria
SELECT
    p.categoria,
    COUNT(DISTINCT f.pedido_id) AS total_pedidos,
    COUNT(DISTINCT CASE WHEN f.status_pedido = 'cancelado' THEN f.pedido_id END) AS pedidos_cancelados,
    ROUND(
        100.0 * COUNT(DISTINCT CASE WHEN f.status_pedido = 'cancelado' THEN f.pedido_id END)
        / NULLIF(COUNT(DISTINCT f.pedido_id), 0),
        2
    ) AS taxa_cancelamento_pct
FROM dw.fato_vendas f
INNER JOIN dw.dim_produto p
    ON f.produto_sk = p.produto_sk
GROUP BY p.categoria
ORDER BY taxa_cancelamento_pct DESC;
