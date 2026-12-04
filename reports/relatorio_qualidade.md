# Relatório de qualidade de dados — antes x depois do tratamento

> Gerado automaticamente por `ml/quality_rules.py` (versão dos dados: `dados-v1.0.0`).
> Não edite à mão: rode `python ml/prepare_data.py && python ml/quality_rules.py`.

- **Antes**: junção bruta no nível pedido, sem nenhum tratamento — 99441 pedidos.
- **Depois**: base tratada da variante B (entregues, janela 2017-01 a 2018-08) — 96203 pedidos.
- "Avaliados" exclui nulos nas regras de acurácia (nulo é medido pela regra de completude).
- Violações que permanecem "depois" são analisadas em `notebooks/02_governanca_qualidade.ipynb`.

## Regras no nível do pedido

| id | dimensao | descricao | avaliados_antes | violacoes_antes | pct_antes | avaliados_depois | violacoes_depois | pct_depois |
|---|---|---|---|---|---|---|---|---|
| ACU-01 | acurácia | valor dos produtos > 0 | 98666 | 0 | 0.0 | 96203 | 0 | 0.0 |
| ACU-02 | acurácia | valor do frete >= 0 | 98666 | 0 | 0.0 | 96203 | 0 | 0.0 |
| ACU-03 | acurácia | parcelas entre 1 e 24 | 99440 | 2 | 0.002 | 96203 | 0 | 0.0 |
| ACU-04 | acurácia | UF do cliente é uma das 27 UFs | 99441 | 0 | 0.0 | 96203 | 0 | 0.0 |
| ACU-05 | acurácia | UF do vendedor é uma das 27 UFs | 98666 | 0 | 0.0 | 96203 | 0 | 0.0 |
| ACU-06 | acurácia | peso total > 0 g | 98650 | 6 | 0.006 | 96181 | 0 | 0.0 |
| ACU-07 | acurácia | volume total > 0 cm³ | 98650 | 0 | 0.0 | 96187 | 0 | 0.0 |
| ACU-08 | acurácia | tipo de pagamento em ['credit_card', 'boleto', 'voucher', 'debit_card'] | 99440 | 3 | 0.003 | 96203 | 0 | 0.0 |
| ACU-09 | acurácia | categoria pertence ao catálogo (74 valores) | 97251 | 0 | 0.0 | 96203 | 0 | 0.0 |
| ACU-10 | acurácia | qtd. de itens entre 1 e 50 | 98666 | 0 | 0.0 | 96203 | 0 | 0.0 |
| ACU-11 | acurácia | valores dentro de limites plausíveis (produtos <= 50 mil, frete <= 5 mil, peso <= 500 kg, volume <= 10 m³) | 98666 | 0 | 0.0 | 96203 | 0 | 0.0 |
| COM-01 | completude | campos obrigatórios preenchidos (data_compra, data_estimada_entrega, uf_cliente, uf_vendedor, categoria_principal, qtd_itens, qtd_vendedores, valor_produtos, valor_frete, tipo_pagamento, parcelas) | 99441 | 2191 | 2.203 | 96203 | 0 | 0.0 |
| COM-02 | completude | peso e volume preenchidos | 99441 | 791 | 0.795 | 96203 | 22 | 0.023 |
| CON-01 | consistência | data estimada de entrega posterior à compra | 99441 | 0 | 0.0 | 96203 | 0 | 0.0 |
| CON-02 | consistência | prazo prometido entre 1 e 180 dias | 99441 | 0 | 0.0 | 96203 | 0 | 0.0 |
| CON-03 | consistência | qtd. de vendedores <= qtd. de itens | 98666 | 0 | 0.0 | 96203 | 0 | 0.0 |
| CON-04 | consistência | parcelamento (> 1) só em cartão de crédito | 99440 | 213 | 0.214 | 96203 | 0 | 0.0 |
| CON-05 | consistência | valor pago = produtos + frete (tolerância R$ 1) | 98665 | 250 | 0.253 | 96203 | 242 | 0.252 |
| CON-06 | consistência | status 'delivered' <=> existe data de entrega | 99441 | 14 | 0.014 | 96203 | 0 | 0.0 |
| CON-07 | consistência | ordem das datas: compra <= envio à transportadora <= entrega | 96475 | 188 | 0.195 | 96202 | 184 | 0.191 |
| TEM-01 | tempestividade | compra dentro da janela de dados confiáveis (2017-01-01 a 2018-08-31) | 99441 | 349 | 0.351 | 96203 | 0 | 0.0 |
| TEM-02 | tempestividade | data da compra não está no futuro | 99441 | 0 | 0.0 | 96203 | 0 | 0.0 |
| TEM-03 | tempestividade | pedido com desfecho conhecido (entregue) na data da extração | 99441 | 2965 | 2.982 | 96203 | 0 | 0.0 |
| UNI-01 | unicidade | um registro por pedido (pedido_id único) | 99441 | 0 | 0.0 | 96203 | 0 | 0.0 |

## Regras nas tabelas brutas (antes da junção)

Depois do tratamento essas tabelas deixam de existir isoladamente (viram colunas agregadas do pedido),
por isso só há medição "antes"; o tratamento de cada caso está em `reports/armadilhas_olist.csv`.

| id | dimensao | descricao | avaliados_antes | violacoes_antes | pct_antes |
|---|---|---|---|---|---|
| T-UNI-01 | unicidade | review_id único em order_reviews | 99224 | 1603 | 1.616 |
| T-UNI-02 | unicidade | no máximo uma avaliação por pedido | 99224 | 1098 | 1.107 |
| T-UNI-03 | unicidade | um único par lat/long por prefixo de CEP no geolocation | 1000163 | 998482 | 99.832 |
| T-INT-01 | integridade | order_items -> orders, products, sellers (FK existe) | 112650 | 0 | 0.0 |
| T-INT-02 | integridade | orders -> customers (FK existe) | 99441 | 0 | 0.0 |
| T-INT-03 | integridade | todo pedido tem ao menos um item | 99441 | 775 | 0.779 |
| T-ACU-01 | acurácia | ponto do geolocation dentro do território brasileiro | 1000163 | 42 | 0.004 |
| T-ACU-02 | acurácia | valor de cada pagamento > 0 | 103886 | 9 | 0.009 |
| T-ACU-03 | acurácia | peso do produto > 0 g | 32949 | 4 | 0.012 |
| T-COM-01 | completude | produto com categoria | 32951 | 610 | 1.851 |
| T-COM-02 | completude | categoria do produto tem tradução | 32341 | 13 | 0.04 |
| T-COM-03 | completude | pedido tem data de aprovação | 99441 | 160 | 0.161 |

## Regras que valem para um pedido individual -> reimplementadas na API Java

| id | descricao | equivalente_api |
|---|---|---|
| ACU-01 | valor dos produtos > 0 | valorProdutos: @NotNull @Positive |
| ACU-02 | valor do frete >= 0 | valorFrete: @NotNull @PositiveOrZero |
| ACU-03 | parcelas entre 1 e 24 | parcelas: @NotNull @Min(1) @Max(24) |
| ACU-04 | UF do cliente é uma das 27 UFs | ufCliente: @NotNull enum Uf (27 valores) -> 400 se inválida |
| ACU-05 | UF do vendedor é uma das 27 UFs | ufVendedor: @NotNull enum Uf |
| ACU-06 | peso total > 0 g | pesoTotalG: @NotNull @Positive |
| ACU-07 | volume total > 0 cm³ | volumeTotalCm3: @NotNull @Positive |
| ACU-08 | tipo de pagamento em ['credit_card', 'boleto', 'voucher', 'debit_card'] | tipoPagamento: @NotNull enum TipoPagamento |
| ACU-09 | categoria pertence ao catálogo (74 valores) | categoriaPrincipal: @NotBlank + CategoriaValidator (lista do input_schema) -> 422 |
| ACU-10 | qtd. de itens entre 1 e 50 | qtdItens: @NotNull @Min(1) @Max(50) |
| ACU-11 | valores dentro de limites plausíveis (produtos <= 50 mil, frete <= 5 mil, peso <= 500 kg, volume <= 10 m³) | @DecimalMax / @Max nos 4 campos |
| COM-01 | campos obrigatórios preenchidos (data_compra, data_estimada_entrega, uf_cliente, uf_vendedor, categoria_principal, qtd_itens, qtd_vendedores, valor_produtos, valor_frete, tipo_pagamento, parcelas) | @NotNull / @NotBlank em todos esses campos -> 400 |
| COM-02 | peso e volume preenchidos | pesoTotalG, volumeTotalCm3: @NotNull (no treino, o faltante é imputado pela mediana no Pipeline) |
| CON-01 | data estimada de entrega posterior à compra | @AssertTrue isDataEstimadaPosteriorACompra() no DTO -> 400 |
| CON-02 | prazo prometido entre 1 e 180 dias | @AssertTrue isPrazoPlausivel() no DTO -> 400 |
| CON-03 | qtd. de vendedores <= qtd. de itens | @AssertTrue isVendedoresAteItens() no DTO -> 400 |
| CON-04 | parcelamento (> 1) só em cartão de crédito | @AssertTrue isParcelamentoSoNoCredito() no DTO -> 400 |
| TEM-02 | data da compra não está no futuro | dataCompra: @NotNull @PastOrPresent |
