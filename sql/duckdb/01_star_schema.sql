-- Modelagem dimensional (Star Schema) na camada Gold
-- Grao da fato_vendas: 1 linha por item de pedido (pedido_id + item_seq)

CREATE SCHEMA IF NOT EXISTS dw;

CREATE OR REPLACE TABLE dw.dim_calendario AS
WITH datas AS (
    SELECT CAST(range AS DATE) AS data
    FROM range(DATE '2024-01-01', DATE '2027-01-01', INTERVAL 1 DAY)
)
SELECT
    CAST(strftime(data, '%Y%m%d') AS INTEGER) AS data_sk,
    data,
    EXTRACT(YEAR FROM data)::INTEGER AS ano,
    EXTRACT(QUARTER FROM data)::INTEGER AS trimestre,
    EXTRACT(MONTH FROM data)::INTEGER AS mes,
    CASE EXTRACT(MONTH FROM data)::INTEGER
        WHEN 1 THEN 'Jan'
        WHEN 2 THEN 'Fev'
        WHEN 3 THEN 'Mar'
        WHEN 4 THEN 'Abr'
        WHEN 5 THEN 'Mai'
        WHEN 6 THEN 'Jun'
        WHEN 7 THEN 'Jul'
        WHEN 8 THEN 'Ago'
        WHEN 9 THEN 'Set'
        WHEN 10 THEN 'Out'
        WHEN 11 THEN 'Nov'
        WHEN 12 THEN 'Dez'
    END AS nome_mes,
    strftime(data, '%Y-%m') AS ano_mes,
    EXTRACT(ISODOW FROM data)::INTEGER AS dia_semana_num,
    CASE EXTRACT(ISODOW FROM data)::INTEGER
        WHEN 1 THEN 'Segunda'
        WHEN 2 THEN 'Terca'
        WHEN 3 THEN 'Quarta'
        WHEN 4 THEN 'Quinta'
        WHEN 5 THEN 'Sexta'
        WHEN 6 THEN 'Sabado'
        WHEN 7 THEN 'Domingo'
    END AS dia_semana,
    CASE WHEN EXTRACT(ISODOW FROM data) IN (6, 7) THEN 1 ELSE 0 END AS fim_de_semana
FROM datas;


CREATE OR REPLACE TABLE dw.dim_cliente AS
SELECT
    ROW_NUMBER() OVER (ORDER BY cliente_id) AS cliente_sk,
    cliente_id,
    cidade,
    uf,
    regiao,
    CAST(data_cadastro AS DATE) AS data_cadastro
FROM stg_clientes;


CREATE OR REPLACE TABLE dw.dim_produto AS
SELECT
    ROW_NUMBER() OVER (ORDER BY produto_id) AS produto_sk,
    produto_id,
    categoria,
    ROUND(preco_lista, 2) AS preco_lista,
    ROUND(custo_unitario, 2) AS custo_unitario,
    peso_gramas,
    CASE
        WHEN preco_lista < 100 THEN 'Ate R$ 100'
        WHEN preco_lista < 250 THEN 'R$ 100 a R$ 249'
        WHEN preco_lista < 500 THEN 'R$ 250 a R$ 499'
        ELSE 'Acima de R$ 500'
    END AS faixa_preco
FROM stg_produtos;


CREATE OR REPLACE TABLE dw.dim_pagamento AS
WITH combinacoes AS (
    SELECT DISTINCT
        tipo_pagamento,
        parcelas
    FROM stg_pagamentos
)
SELECT
    ROW_NUMBER() OVER (ORDER BY tipo_pagamento, parcelas) AS pagamento_sk,
    tipo_pagamento,
    parcelas,
    CASE
        WHEN parcelas = 1 THEN 'A vista'
        WHEN parcelas <= 3 THEN '2 a 3x'
        WHEN parcelas <= 6 THEN '4 a 6x'
        ELSE '7x ou mais'
    END AS faixa_parcelamento
FROM combinacoes;


CREATE OR REPLACE TABLE dw.fato_vendas AS
WITH aval_por_pedido AS (
    SELECT
        pedido_id,
        AVG(nota) AS nota_avaliacao
    FROM stg_avaliacoes
    GROUP BY pedido_id
),
pag_principal AS (
    SELECT
        pedido_id,
        tipo_pagamento,
        parcelas
    FROM stg_pagamentos
    WHERE sequencia_pagamento = 1
)
SELECT
    ROW_NUMBER() OVER (ORDER BY p.data_compra, i.pedido_id, i.item_seq) AS venda_sk,
    i.pedido_id,
    i.item_seq,
    CAST(strftime(CAST(p.data_compra AS DATE), '%Y%m%d') AS INTEGER) AS data_compra_sk,
    CASE
        WHEN p.data_entrega_real IS NOT NULL
        THEN CAST(strftime(CAST(p.data_entrega_real AS DATE), '%Y%m%d') AS INTEGER)
        ELSE NULL
    END AS data_entrega_sk,
    dc.cliente_sk,
    dp.produto_sk,
    dpg.pagamento_sk,
    p.status_pedido,
    i.quantidade,
    ROUND(i.preco_unitario, 2) AS preco_unitario,
    ROUND(i.valor_frete, 2) AS valor_frete,
    ROUND(i.quantidade * i.preco_unitario, 2) AS receita_bruta,
    ROUND(i.quantidade * dp.custo_unitario, 2) AS custo_total,
    ROUND((i.quantidade * i.preco_unitario) - (i.quantidade * dp.custo_unitario), 2) AS margem_bruta,
    ROUND((i.quantidade * i.preco_unitario) + i.valor_frete, 2) AS valor_total_item,
    DATEDIFF('day', CAST(p.data_compra AS DATE), CAST(p.data_entrega_estimada AS DATE)) AS prazo_estimado_dias,
    CASE
        WHEN p.data_entrega_real IS NOT NULL
        THEN DATEDIFF('day', CAST(p.data_compra AS DATE), CAST(p.data_entrega_real AS DATE))
        ELSE NULL
    END AS prazo_real_dias,
    CASE
        WHEN p.data_entrega_real IS NOT NULL
        THEN GREATEST(0, DATEDIFF('day', CAST(p.data_entrega_estimada AS DATE), CAST(p.data_entrega_real AS DATE)))
        ELSE NULL
    END AS dias_atraso,
    CASE
        WHEN p.status_pedido = 'entregue' AND p.data_entrega_real IS NOT NULL
        THEN CASE WHEN CAST(p.data_entrega_real AS DATE) <= CAST(p.data_entrega_estimada AS DATE) THEN 1 ELSE 0 END
        ELSE NULL
    END AS entregue_no_prazo,
    av.nota_avaliacao
FROM stg_itens_pedido i
INNER JOIN stg_pedidos p
    ON i.pedido_id = p.pedido_id
INNER JOIN dw.dim_cliente dc
    ON p.cliente_id = dc.cliente_id
INNER JOIN dw.dim_produto dp
    ON i.produto_id = dp.produto_id
INNER JOIN pag_principal pp
    ON p.pedido_id = pp.pedido_id
INNER JOIN dw.dim_pagamento dpg
    ON pp.tipo_pagamento = dpg.tipo_pagamento
   AND pp.parcelas = dpg.parcelas
LEFT JOIN aval_por_pedido av
    ON p.pedido_id = av.pedido_id;
