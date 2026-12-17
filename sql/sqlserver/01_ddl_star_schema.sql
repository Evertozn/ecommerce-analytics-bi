-- DDL do modelo dimensional (Star Schema) para Microsoft SQL Server (T-SQL)
-- Schemas separados: dw (tabelas dimensionais e fato) e analytics (views de consumo BI)

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = 'dw')
    EXEC('CREATE SCHEMA dw');
GO

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = 'analytics')
    EXEC('CREATE SCHEMA analytics');
GO

IF OBJECT_ID('dw.fato_vendas', 'U') IS NOT NULL DROP TABLE dw.fato_vendas;
IF OBJECT_ID('dw.dim_pagamento', 'U') IS NOT NULL DROP TABLE dw.dim_pagamento;
IF OBJECT_ID('dw.dim_produto', 'U') IS NOT NULL DROP TABLE dw.dim_produto;
IF OBJECT_ID('dw.dim_cliente', 'U') IS NOT NULL DROP TABLE dw.dim_cliente;
IF OBJECT_ID('dw.dim_calendario', 'U') IS NOT NULL DROP TABLE dw.dim_calendario;
GO

CREATE TABLE dw.dim_calendario (
    data_sk         INT          NOT NULL,
    data            DATE         NOT NULL,
    ano             SMALLINT     NOT NULL,
    trimestre       TINYINT      NOT NULL,
    mes             TINYINT      NOT NULL,
    nome_mes        NVARCHAR(10) NOT NULL,
    ano_mes         CHAR(7)      NOT NULL,
    dia_semana_num  TINYINT      NOT NULL,
    dia_semana      NVARCHAR(15) NOT NULL,
    fim_de_semana   BIT          NOT NULL,
    CONSTRAINT PK_dim_calendario PRIMARY KEY CLUSTERED (data_sk),
    CONSTRAINT UQ_dim_calendario_data UNIQUE (data)
);
GO

CREATE TABLE dw.dim_cliente (
    cliente_sk      INT           NOT NULL,
    cliente_id      VARCHAR(20)   NOT NULL,
    cidade          NVARCHAR(100) NOT NULL,
    uf              CHAR(2)       NOT NULL,
    regiao          NVARCHAR(30)  NOT NULL,
    data_cadastro   DATE          NOT NULL,
    CONSTRAINT PK_dim_cliente PRIMARY KEY CLUSTERED (cliente_sk),
    CONSTRAINT UQ_dim_cliente_nk UNIQUE (cliente_id)
);
GO

CREATE TABLE dw.dim_produto (
    produto_sk      INT            NOT NULL,
    produto_id      VARCHAR(20)    NOT NULL,
    categoria       NVARCHAR(60)   NOT NULL,
    preco_lista     DECIMAL(12, 2) NOT NULL,
    custo_unitario  DECIMAL(12, 2) NOT NULL,
    peso_gramas     INT            NOT NULL,
    faixa_preco     NVARCHAR(30)   NOT NULL,
    CONSTRAINT PK_dim_produto PRIMARY KEY CLUSTERED (produto_sk),
    CONSTRAINT UQ_dim_produto_nk UNIQUE (produto_id)
);
GO

CREATE TABLE dw.dim_pagamento (
    pagamento_sk        INT          NOT NULL,
    tipo_pagamento      VARCHAR(30)  NOT NULL,
    parcelas            TINYINT      NOT NULL,
    faixa_parcelamento  NVARCHAR(20) NOT NULL,
    CONSTRAINT PK_dim_pagamento PRIMARY KEY CLUSTERED (pagamento_sk)
);
GO

CREATE TABLE dw.fato_vendas (
    venda_sk            BIGINT         NOT NULL,
    pedido_id           VARCHAR(20)    NOT NULL,
    item_seq            SMALLINT       NOT NULL,
    data_compra_sk      INT            NOT NULL,
    data_entrega_sk     INT            NULL,
    cliente_sk          INT            NOT NULL,
    produto_sk          INT            NOT NULL,
    pagamento_sk        INT            NOT NULL,
    status_pedido       VARCHAR(20)    NOT NULL,
    quantidade          SMALLINT       NOT NULL,
    preco_unitario      DECIMAL(12, 2) NOT NULL,
    valor_frete         DECIMAL(12, 2) NOT NULL,
    receita_bruta       DECIMAL(12, 2) NOT NULL,
    custo_total         DECIMAL(12, 2) NOT NULL,
    margem_bruta        DECIMAL(12, 2) NOT NULL,
    valor_total_item    DECIMAL(12, 2) NOT NULL,
    prazo_estimado_dias SMALLINT       NULL,
    prazo_real_dias     SMALLINT       NULL,
    dias_atraso         SMALLINT       NULL,
    entregue_no_prazo   BIT            NULL,
    nota_avaliacao      DECIMAL(3, 2)  NULL,
    CONSTRAINT PK_fato_vendas PRIMARY KEY CLUSTERED (venda_sk),
    CONSTRAINT UQ_fato_vendas_grao UNIQUE (pedido_id, item_seq),
    CONSTRAINT FK_fato_vendas_data_compra FOREIGN KEY (data_compra_sk) REFERENCES dw.dim_calendario (data_sk),
    CONSTRAINT FK_fato_vendas_data_entrega FOREIGN KEY (data_entrega_sk) REFERENCES dw.dim_calendario (data_sk),
    CONSTRAINT FK_fato_vendas_cliente FOREIGN KEY (cliente_sk) REFERENCES dw.dim_cliente (cliente_sk),
    CONSTRAINT FK_fato_vendas_produto FOREIGN KEY (produto_sk) REFERENCES dw.dim_produto (produto_sk),
    CONSTRAINT FK_fato_vendas_pagamento FOREIGN KEY (pagamento_sk) REFERENCES dw.dim_pagamento (pagamento_sk)
);
GO

-- Indices voltados para consultas analiticas e carga de BI
CREATE NONCLUSTERED INDEX IX_fato_vendas_data_status
    ON dw.fato_vendas (data_compra_sk, status_pedido)
    INCLUDE (pedido_id, cliente_sk, produto_sk, receita_bruta, margem_bruta, valor_frete);
GO

CREATE NONCLUSTERED INDEX IX_fato_vendas_cliente
    ON dw.fato_vendas (cliente_sk)
    INCLUDE (pedido_id, receita_bruta, entregue_no_prazo, nota_avaliacao);
GO

CREATE NONCLUSTERED INDEX IX_fato_vendas_produto
    ON dw.fato_vendas (produto_sk)
    INCLUDE (pedido_id, quantidade, receita_bruta, margem_bruta);
GO
