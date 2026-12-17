# Guia do Modelo no Power BI

Este diretorio reune os artefatos para montar o relatorio no Power BI Desktop a partir das tabelas exportadas pelo ETL (`data/processed/*.csv`) ou diretamente conectando no SQL Server (`sql/sqlserver/`).

## 1. Importacao das tabelas

Importe as 5 tabelas da camada Gold:
- `fato_vendas`
- `dim_calendario`
- `dim_cliente`
- `dim_produto`
- `dim_pagamento`

## 2. Configuracao de relacionamentos (Star Schema)

Todos os relacionamentos devem ser **1 para muitos (`1:*`)** com direcao de filtro unico (`Dimensao -> Fato`):

| Dimensao (Lado 1) | Fato (Lado *) | Status |
|---|---|---|
| `dim_calendario[data_sk]` | `fato_vendas[data_compra_sk]` | Ativo |
| `dim_calendario[data_sk]` | `fato_vendas[data_entrega_sk]` | Inativo (usado via `USERELATIONSHIP`) |
| `dim_cliente[cliente_sk]` | `fato_vendas[cliente_sk]` | Ativo |
| `dim_produto[produto_sk]` | `fato_vendas[produto_sk]` | Ativo |
| `dim_pagamento[pagamento_sk]` | `fato_vendas[pagamento_sk]` | Ativo |

## 3. Boas praticas aplicadas no modelo

1. Marcar `dim_calendario` como **Tabela de Datas** usando a coluna `dim_calendario[data]`.
2. Ocultar as chaves substitutas (`*_sk`) na `fato_vendas` na exibicao de relatorio para evitar agregacoes acidentais.
3. Criar uma tabela vazia `_Medidas` para centralizar as formulas de `powerbi/medidas_dax.dax`.
4. Aplicar o tema visual via **Exibicao > Temas > Procurar temas > `tema_powerbi.json`**.
