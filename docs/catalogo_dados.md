# Catálogo e dicionário de dados

> Gerado por `ml/catalogo.py` a partir dos dados reais (versão `dados-v1.0.0`). O mesmo conteúdo está em `docs/catalogo_dados.csv`. `pct_faltantes` é calculado no código: colunas brutas sobre a tabela original; colunas de pedido/derivadas sobre a base tratada.

## Resumo da classificação LGPD por nível

| nivel | não pessoal | pessoal | pessoal sensível |
|---|---|---|---|
| bruta | 28 | 23 | 1 |
| derivada | 7 | 1 | 0 |
| pedido | 20 | 5 | 0 |

## Dicionário completo

| coluna | origem | descricao | tipo | valores_validos | responsavel | pct_faltantes |
|---|---|---|---|---|---|---|
| order_id | olist_orders_dataset.csv | identificador do pedido | texto (hash 32) | único | Steward de Logística | 0.0 |
| customer_id | olist_orders_dataset.csv | id do cliente NAQUELE pedido (muda a cada pedido) | texto | FK customers | Steward de Atendimento/CRM | 0.0 |
| order_status | olist_orders_dataset.csv | status final do pedido | categórico | delivered, shipped, canceled, unavailable, invoiced, processing, created, approved | Steward de Logística | 0.0 |
| order_purchase_timestamp | olist_orders_dataset.csv | data e hora da compra | datetime | 2017-01-01 a 2018-08-31 | Steward de Logística | 0.0 |
| order_approved_at | olist_orders_dataset.csv | data e hora da aprovação do pagamento | datetime | >= compra | Steward Financeiro | 0.161 |
| order_delivered_carrier_date | olist_orders_dataset.csv | data de entrega à transportadora | datetime | >= compra | Steward de Logística | 1.793 |
| order_delivered_customer_date | olist_orders_dataset.csv | data real de entrega ao cliente | datetime | >= compra | Steward de Logística | 2.982 |
| order_estimated_delivery_date | olist_orders_dataset.csv | data de entrega prometida ao cliente | data | > compra | Steward de Logística | 0.0 |
| order_id | olist_order_items_dataset.csv | pedido do item | texto | FK orders | Steward de Logística | 0.0 |
| order_item_id | olist_order_items_dataset.csv | número sequencial do item no pedido (1 linha = 1 unidade) | inteiro | >= 1 | Steward de Logística | 0.0 |
| product_id | olist_order_items_dataset.csv | produto | texto | FK products | Steward de Catálogo | 0.0 |
| seller_id | olist_order_items_dataset.csv | vendedor do item | texto | FK sellers | Steward de Logística | 0.0 |
| shipping_limit_date | olist_order_items_dataset.csv | prazo para o vendedor postar o item | datetime | > compra | Steward de Logística | 0.0 |
| price | olist_order_items_dataset.csv | preço do item | decimal (R$) | > 0 | Steward Financeiro | 0.0 |
| freight_value | olist_order_items_dataset.csv | frete do item | decimal (R$) | >= 0 | Steward Financeiro | 0.0 |
| order_id | olist_order_payments_dataset.csv | pedido | texto | FK orders | Steward Financeiro | 0.0 |
| payment_sequential | olist_order_payments_dataset.csv | sequência do pagamento no pedido | inteiro | >= 1 | Steward Financeiro | 0.0 |
| payment_type | olist_order_payments_dataset.csv | meio de pagamento | categórico | credit_card, boleto, voucher, debit_card | Steward Financeiro | 0.0 |
| payment_installments | olist_order_payments_dataset.csv | número de parcelas | inteiro | 1 a 24 | Steward Financeiro | 0.0 |
| payment_value | olist_order_payments_dataset.csv | valor pago naquela linha | decimal (R$) | > 0 | Steward Financeiro | 0.0 |
| review_id | olist_order_reviews_dataset.csv | id da avaliação (NÃO é único) | texto | - | Steward de Atendimento/CRM | 0.0 |
| order_id | olist_order_reviews_dataset.csv | pedido avaliado | texto | FK orders | Steward de Atendimento/CRM | 0.0 |
| review_score | olist_order_reviews_dataset.csv | nota de 1 a 5 | inteiro | 1-5 | Steward de Atendimento/CRM | 0.0 |
| review_comment_title | olist_order_reviews_dataset.csv | título do comentário | texto livre | - | Steward de Atendimento/CRM | 88.342 |
| review_comment_message | olist_order_reviews_dataset.csv | comentário livre do cliente | texto livre | - | Steward de Atendimento/CRM | 58.703 |
| review_creation_date | olist_order_reviews_dataset.csv | data de envio da pesquisa | datetime | - | Steward de Atendimento/CRM | 0.0 |
| review_answer_timestamp | olist_order_reviews_dataset.csv | data da resposta | datetime | - | Steward de Atendimento/CRM | 0.0 |
| customer_id | olist_customers_dataset.csv | id do cliente no pedido | texto | único | Steward de Atendimento/CRM | 0.0 |
| customer_unique_id | olist_customers_dataset.csv | identificador da PESSOA cliente | texto | - | Steward de Atendimento/CRM | 0.0 |
| customer_zip_code_prefix | olist_customers_dataset.csv | 5 primeiros dígitos do CEP do cliente | texto | 5 dígitos | Steward de Atendimento/CRM | 0.0 |
| customer_city | olist_customers_dataset.csv | cidade do cliente | texto | - | Steward de Atendimento/CRM | 0.0 |
| customer_state | olist_customers_dataset.csv | UF do cliente | categórico | 27 UFs | Steward de Atendimento/CRM | 0.0 |
| seller_id | olist_sellers_dataset.csv | id do vendedor | texto | único | Steward de Logística | 0.0 |
| seller_zip_code_prefix | olist_sellers_dataset.csv | prefixo do CEP do vendedor | texto | 5 dígitos | Steward de Logística | 0.0 |
| seller_city | olist_sellers_dataset.csv | cidade do vendedor | texto | - | Steward de Logística | 0.0 |
| seller_state | olist_sellers_dataset.csv | UF do vendedor | categórico | 27 UFs | Steward de Logística | 0.0 |
| product_id | olist_products_dataset.csv | id do produto | texto | único | Steward de Catálogo | 0.0 |
| product_category_name | olist_products_dataset.csv | categoria (português) | categórico | 74 categorias + sem_categoria | Steward de Catálogo | 1.851 |
| product_name_lenght | olist_products_dataset.csv | nº de caracteres do nome do produto | inteiro | >= 0 | Steward de Catálogo | 1.851 |
| product_description_lenght | olist_products_dataset.csv | nº de caracteres da descrição | inteiro | >= 0 | Steward de Catálogo | 1.851 |
| product_photos_qty | olist_products_dataset.csv | nº de fotos do anúncio | inteiro | >= 0 | Steward de Catálogo | 1.851 |
| product_weight_g | olist_products_dataset.csv | peso do produto (g) | inteiro | > 0 | Steward de Catálogo | 0.006 |
| product_length_cm | olist_products_dataset.csv | comprimento (cm) | inteiro | > 0 | Steward de Catálogo | 0.006 |
| product_height_cm | olist_products_dataset.csv | altura (cm) | inteiro | > 0 | Steward de Catálogo | 0.006 |
| product_width_cm | olist_products_dataset.csv | largura (cm) | inteiro | > 0 | Steward de Catálogo | 0.006 |
| geolocation_zip_code_prefix | olist_geolocation_dataset.csv | prefixo de CEP | texto | 5 dígitos | Steward de Logística | 0.0 |
| geolocation_lat | olist_geolocation_dataset.csv | latitude | decimal | -33,8 a 5,3 | Steward de Logística | 0.0 |
| geolocation_lng | olist_geolocation_dataset.csv | longitude | decimal | -74,0 a -34,7 | Steward de Logística | 0.0 |
| geolocation_city | olist_geolocation_dataset.csv | cidade | texto | - | Steward de Logística | 0.0 |
| geolocation_state | olist_geolocation_dataset.csv | UF | categórico | 27 UFs | Steward de Logística | 0.0 |
| product_category_name | product_category_name_translation.csv | categoria em português | texto | - | Steward de Catálogo | 0.0 |
| product_category_name_english | product_category_name_translation.csv | categoria em inglês | texto | - | Steward de Catálogo | 0.0 |
| pedido_id | pedidos_tratados (prepare_data.py) | pedido pseudonimizado (prefixo P) | texto (16 hex) | único | Steward de Dados do Modelo | 0.0 |
| cliente_id | pedidos_tratados (prepare_data.py) | cliente pseudonimizado (prefixo C) | texto (16 hex) | - | Steward de Dados do Modelo | 0.0 |
| uf_cliente | pedidos_tratados (prepare_data.py) | UF do cliente | categórico | 27 UFs | Steward de Atendimento/CRM | 0.0 |
| data_compra | pedidos_tratados (prepare_data.py) | data e hora da compra | datetime | janela do modelo | Steward de Logística | 0.0 |
| data_estimada_entrega | pedidos_tratados (prepare_data.py) | data prometida | data | > data_compra | Steward de Logística | 0.0 |
| qtd_itens | pedidos_tratados (prepare_data.py) | unidades no pedido | inteiro | 1-50 | Steward de Logística | 0.0 |
| qtd_produtos_distintos | pedidos_tratados (prepare_data.py) | produtos diferentes no pedido | inteiro | >= 1 | Steward de Logística | 0.0 |
| qtd_vendedores | pedidos_tratados (prepare_data.py) | vendedores distintos no pedido | inteiro | 1..qtd_itens | Steward de Logística | 0.0 |
| valor_produtos | pedidos_tratados (prepare_data.py) | soma dos preços | decimal (R$) | > 0 | Steward Financeiro | 0.0 |
| valor_frete | pedidos_tratados (prepare_data.py) | soma dos fretes | decimal (R$) | >= 0 | Steward Financeiro | 0.0 |
| peso_total_g | pedidos_tratados (prepare_data.py) | peso somado dos itens | decimal (g) | > 0 | Steward de Catálogo | 0.023 |
| volume_total_cm3 | pedidos_tratados (prepare_data.py) | volume somado dos itens | decimal (cm³) | > 0 | Steward de Catálogo | 0.017 |
| pos_prazo_postagem_vendedor | pedidos_tratados (prepare_data.py) | shipping_limit_date máximo | datetime | - | Steward de Logística | 0.0 |
| categoria_principal | pedidos_tratados (prepare_data.py) | categoria do item mais caro | categórico | catálogo | Steward de Catálogo | 0.0 |
| vendedor_id | pedidos_tratados (prepare_data.py) | vendedor do item principal pseudonimizado (prefixo V) | texto (16 hex) | - | Steward de Dados do Modelo | 0.0 |
| uf_vendedor | pedidos_tratados (prepare_data.py) | UF do vendedor do item mais caro | categórico | 27 UFs | Steward de Logística | 0.0 |
| parcelas | pedidos_tratados (prepare_data.py) | parcelas (1 se não for cartão de crédito) | inteiro | 1-24 | Steward Financeiro | 0.0 |
| valor_pago | pedidos_tratados (prepare_data.py) | soma dos pagamentos | decimal (R$) | > 0 | Steward Financeiro | 0.0 |
| qtd_pagamentos | pedidos_tratados (prepare_data.py) | linhas de pagamento | inteiro | >= 1 | Steward Financeiro | 0.0 |
| tipo_pagamento | pedidos_tratados (prepare_data.py) | meio de pagamento principal | categórico | credit_card, boleto, voucher, debit_card | Steward Financeiro | 0.0 |
| pos_status | pedidos_tratados (prepare_data.py) | status final | categórico | delivered | Steward de Logística | 0.0 |
| pos_data_aprovacao | pedidos_tratados (prepare_data.py) | aprovação | datetime | - | Steward Financeiro | 0.015 |
| pos_data_envio_transportadora | pedidos_tratados (prepare_data.py) | envio à transportadora | datetime | - | Steward de Logística | 0.001 |
| pos_data_entrega_cliente | pedidos_tratados (prepare_data.py) | entrega real | datetime | - | Steward de Logística | 0.0 |
| atrasado | pedidos_tratados (prepare_data.py) | 1 = entregue em dia posterior à data prometida | binário | 0, 1 | Steward de Dados do Modelo | 0.0 |
| prazo_prometido_dias | Pipeline (ml/olist_features.py) | prazo de entrega prometido ao cliente, em dias (data estimada - data da compra) | numérico | - | Steward de Dados do Modelo | 0.0 |
| dia_semana_compra | Pipeline (ml/olist_features.py) | dia da semana da compra (0 = segunda ... 6 = domingo) | categórico | - | Steward de Dados do Modelo | 0.0 |
| mes_compra | Pipeline (ml/olist_features.py) | mês da compra (1-12): captura sazonalidade (Black Friday, Natal, Carnaval) | categórico | - | Steward de Dados do Modelo | 0.0 |
| mesma_uf | Pipeline (ml/olist_features.py) | 1 se cliente e vendedor estão na mesma UF | numérico | - | Steward de Dados do Modelo | 0.0 |
| regiao_cliente | Pipeline (ml/olist_features.py) | região do Brasil do cliente (generalização da UF) | categórico | - | Steward de Dados do Modelo | 0.0 |
| regiao_vendedor | Pipeline (ml/olist_features.py) | região do Brasil do vendedor | categórico | - | Steward de Dados do Modelo | 0.0 |
| distancia_uf_km | Pipeline (ml/olist_features.py) | distância aproximada (km) entre o centro da UF do vendedor e o da UF do cliente | numérico | - | Steward de Dados do Modelo | 0.0 |
| frete_sobre_valor | Pipeline (ml/olist_features.py) | frete dividido pelo valor dos produtos | numérico | - | Steward de Dados do Modelo | 0.0 |

## Classificação, uso e tratamento

| coluna | origem | classificacao_lgpd | confidencialidade | uso | tratamento | justificativa |
|---|---|---|---|---|---|---|
| order_id | olist_orders_dataset.csv | pessoal | confidencial | identificador pseudonimizado (não é feature) | HMAC-SHA256 com salt -> pedido_id | liga o pedido a uma pessoa (identificador indireto); precisamos dele para rastrear predições, mas não do valor original |
| customer_id | olist_orders_dataset.csv | pessoal | confidencial | chave de junção (descartada após a junção) | usado só para buscar customer_unique_id e UF | chave técnica; não identifica a pessoa entre pedidos |
| order_status | olist_orders_dataset.csv | não pessoal | interno | removida — vazamento | filtra população (só delivered) e é removido | status final só é conhecido depois; usar como feature revelaria o desfecho |
| order_purchase_timestamp | olist_orders_dataset.csv | pessoal | confidencial | entrada do Pipeline (vira feature derivada) | vira o prazo prometido (com a data estimada); data/hora exata, mês e dia da semana não entram no modelo | momento da decisão; hora exata + UF é quase-identificador, e mês/dia pioraram a previsão de meses futuros (validação temporal) |
| order_approved_at | olist_orders_dataset.csv | não pessoal | interno | removida — vazamento | removida | decisão é no momento da compra; aprovação chega depois (mediana 20 min, p90 ~35 h no boleto) |
| order_delivered_carrier_date | olist_orders_dataset.csv | não pessoal | interno | removida — vazamento | removida | acontece depois da compra e um envio tardio praticamente determina o atraso |
| order_delivered_customer_date | olist_orders_dataset.csv | não pessoal | interno | construção do alvo | usada só para calcular o alvo; removida das features | É o próprio desfecho: usar como feature = vazamento total |
| order_estimated_delivery_date | olist_orders_dataset.csv | não pessoal | interno | entrada do Pipeline (vira feature derivada) | vira prazo_prometido_dias | é mostrada ao cliente no checkout, portanto conhecida no momento da compra |
| order_id | olist_order_items_dataset.csv | pessoal | confidencial | chave de junção (descartada após a junção) | agregação por pedido |  |
| order_item_id | olist_order_items_dataset.csv | não pessoal | interno | agregada no pedido | contado -> qtd_itens | quantidade influencia separação e transporte |
| product_id | olist_order_items_dataset.csv | não pessoal | interno | agregada no pedido | contado -> qtd_produtos_distintos; liga a categoria/peso | não é pessoal; o id em si não entra no modelo (alta cardinalidade, não generaliza) |
| seller_id | olist_order_items_dataset.csv | pessoal | confidencial | identificador pseudonimizado (não é feature) | HMAC -> vendedor_id (do item principal); contado -> qtd_vendedores | vendedor pode ser pessoa física/MEI: tratado como dado pessoal |
| shipping_limit_date | olist_order_items_dataset.csv | não pessoal | interno | removida — vazamento | removida | é calculado a partir da APROVAÇÃO (aprovação + N dias), que não é conhecida na compra |
| price | olist_order_items_dataset.csv | não pessoal | interno | agregada no pedido | somado -> valor_produtos | valor do pedido |
| freight_value | olist_order_items_dataset.csv | não pessoal | interno | agregada no pedido | somado -> valor_frete | frete alto indica distância/peso; conhecido no checkout |
| order_id | olist_order_payments_dataset.csv | pessoal | confidencial | chave de junção (descartada após a junção) | agregação por pedido |  |
| payment_sequential | olist_order_payments_dataset.csv | não pessoal | interno | agregada no pedido | contado -> qtd_pagamentos |  |
| payment_type | olist_order_payments_dataset.csv | não pessoal | interno | agregada no pedido | tipo com maior valor -> tipo_pagamento; not_defined -> nulo | boleto atrasa a aprovação e, portanto, o início do envio |
| payment_installments | olist_order_payments_dataset.csv | não pessoal | interno | agregada no pedido | máximo -> parcelas; 0 -> 1 |  |
| payment_value | olist_order_payments_dataset.csv | não pessoal | interno | auxiliar (qualidade/linhagem, não é feature) | somado -> valor_pago (só para a regra CON-05) | redundante com produtos + frete; não entra no modelo |
| review_id | olist_order_reviews_dataset.csv | pessoal | confidencial | removida — vazamento | tabela inteira removida | posterior à entrega |
| order_id | olist_order_reviews_dataset.csv | pessoal | confidencial | removida — vazamento | tabela inteira removida |  |
| review_score | olist_order_reviews_dataset.csv | pessoal | confidencial | removida — vazamento | removida | é consequência do atraso (vem depois da entrega): usar seria prever o passado |
| review_comment_title | olist_order_reviews_dataset.csv | pessoal | restrito | removida — vazamento | removida | posterior e pode conter dado pessoal |
| review_comment_message | olist_order_reviews_dataset.csv | pessoal sensível | restrito | removida — vazamento | removida | texto livre pode revelar nome, telefone, endereço e até dado sensível (ex.: saúde); posterior à entrega |
| review_creation_date | olist_order_reviews_dataset.csv | não pessoal | interno | removida — vazamento | removida | posterior |
| review_answer_timestamp | olist_order_reviews_dataset.csv | pessoal | confidencial | removida — vazamento | removida | posterior; usada apenas para escolher a avaliação mais recente na junção bruta |
| customer_id | olist_customers_dataset.csv | pessoal | confidencial | chave de junção (descartada após a junção) | descartada após junção |  |
| customer_unique_id | olist_customers_dataset.csv | pessoal | restrito | identificador pseudonimizado (não é feature) | HMAC-SHA256 com salt -> cliente_id | identifica a pessoa entre compras; guardado só pseudonimizado para permitir contagens por cliente sem expor o id |
| customer_zip_code_prefix | olist_customers_dataset.csv | pessoal | restrito | removida — minimização | removida (generalizada para UF/região) | CEP + cidade localiza a residência em áreas pequenas; a UF já carrega a informação logística |
| customer_city | olist_customers_dataset.csv | pessoal | confidencial | removida — minimização | removida | quase-identificador em municípios pequenos; grafias inconsistentes |
| customer_state | olist_customers_dataset.csv | pessoal | confidencial | feature do modelo | mantida -> uf_cliente; gera regiao_cliente e distância | generalização suficiente para logística; sozinha não identifica ninguém |
| seller_id | olist_sellers_dataset.csv | pessoal | confidencial | identificador pseudonimizado (não é feature) | HMAC -> vendedor_id | vendedor pode ser pessoa física |
| seller_zip_code_prefix | olist_sellers_dataset.csv | pessoal | restrito | removida — minimização | removida | vendedor MEI costuma operar no endereço residencial |
| seller_city | olist_sellers_dataset.csv | pessoal | confidencial | removida — minimização | removida | idem |
| seller_state | olist_sellers_dataset.csv | não pessoal | interno | feature do modelo | mantida (vendedor do item mais caro) -> uf_vendedor | origem do envio é determinante para o prazo |
| product_id | olist_products_dataset.csv | não pessoal | interno | chave de junção (descartada após a junção) | descartada após junção |  |
| product_category_name | olist_products_dataset.csv | não pessoal | público | feature do modelo | categoria do item mais caro -> categoria_principal; nulo -> sem_categoria | categorias diferentes têm logística diferente (volumosos, frágeis) |
| product_name_lenght | olist_products_dataset.csv | não pessoal | interno | removida — minimização | não usada | sem relação plausível com o atraso da entrega (necessidade) |
| product_description_lenght | olist_products_dataset.csv | não pessoal | interno | removida — minimização | não usada | idem |
| product_photos_qty | olist_products_dataset.csv | não pessoal | interno | removida — minimização | não usada | idem |
| product_weight_g | olist_products_dataset.csv | não pessoal | interno | agregada no pedido | somado -> peso_total_g; 0 -> nulo | peso define modal e custo de transporte |
| product_length_cm | olist_products_dataset.csv | não pessoal | interno | agregada no pedido | c x a x l somado -> volume_total_cm3 |  |
| product_height_cm | olist_products_dataset.csv | não pessoal | interno | agregada no pedido | idem |  |
| product_width_cm | olist_products_dataset.csv | não pessoal | interno | agregada no pedido | idem |  |
| geolocation_zip_code_prefix | olist_geolocation_dataset.csv | pessoal | restrito | removida — minimização | não usada | vários pares lat/long por prefixo; ligado a cliente vira localização |
| geolocation_lat | olist_geolocation_dataset.csv | pessoal | restrito | auxiliar (qualidade/linhagem, não é feature) | mediana por UF -> centroides_uf.json; ponto individual descartado | lat/long é localização precisa (quase-identificador forte) |
| geolocation_lng | olist_geolocation_dataset.csv | pessoal | restrito | auxiliar (qualidade/linhagem, não é feature) | idem | idem |
| geolocation_city | olist_geolocation_dataset.csv | pessoal | confidencial | removida — minimização | não usada | grafias inconsistentes (niteroi/niterói) |
| geolocation_state | olist_geolocation_dataset.csv | não pessoal | público | auxiliar (qualidade/linhagem, não é feature) | agrupa o centroide |  |
| product_category_name | product_category_name_translation.csv | não pessoal | público | auxiliar (qualidade/linhagem, não é feature) | catálogo |  |
| product_category_name_english | product_category_name_translation.csv | não pessoal | público | auxiliar (qualidade/linhagem, não é feature) | catálogo; 2 traduções completadas manualmente |  |
| pedido_id | pedidos_tratados (prepare_data.py) | pessoal | confidencial | identificador pseudonimizado (não é feature) | HMAC-SHA256(salt, order_id) | rastreabilidade sem ID original |
| cliente_id | pedidos_tratados (prepare_data.py) | pessoal | confidencial | identificador pseudonimizado (não é feature) | HMAC-SHA256(salt, customer_unique_id) | não entra no modelo (evita o modelo 'conhecer' pessoas) |
| uf_cliente | pedidos_tratados (prepare_data.py) | pessoal | confidencial | feature do modelo | - | ver customers.customer_state |
| data_compra | pedidos_tratados (prepare_data.py) | pessoal | confidencial | entrada do Pipeline (vira feature derivada) | - | ver orders |
| data_estimada_entrega | pedidos_tratados (prepare_data.py) | não pessoal | interno | entrada do Pipeline (vira feature derivada) | - | ver orders |
| qtd_itens | pedidos_tratados (prepare_data.py) | não pessoal | interno | feature do modelo | - |  |
| qtd_produtos_distintos | pedidos_tratados (prepare_data.py) | não pessoal | interno | auxiliar (qualidade/linhagem, não é feature) | - | redundante com qtd_itens (correlação alta); fora do modelo para simplificar a entrada |
| qtd_vendedores | pedidos_tratados (prepare_data.py) | não pessoal | interno | feature do modelo | - | mais vendedores = mais envios a coordenar |
| valor_produtos | pedidos_tratados (prepare_data.py) | não pessoal | interno | feature do modelo | - |  |
| valor_frete | pedidos_tratados (prepare_data.py) | não pessoal | interno | feature do modelo | - |  |
| peso_total_g | pedidos_tratados (prepare_data.py) | não pessoal | interno | feature do modelo | nulo imputado pela mediana |  |
| volume_total_cm3 | pedidos_tratados (prepare_data.py) | não pessoal | interno | feature do modelo | nulo imputado pela mediana |  |
| pos_prazo_postagem_vendedor | pedidos_tratados (prepare_data.py) | não pessoal | interno | removida — vazamento | removida no treino | derivado da aprovação |
| categoria_principal | pedidos_tratados (prepare_data.py) | não pessoal | público | feature do modelo | nulo -> sem_categoria |  |
| vendedor_id | pedidos_tratados (prepare_data.py) | pessoal | confidencial | identificador pseudonimizado (não é feature) | HMAC | idem |
| uf_vendedor | pedidos_tratados (prepare_data.py) | não pessoal | interno | feature do modelo | - | ver sellers.seller_state |
| parcelas | pedidos_tratados (prepare_data.py) | não pessoal | interno | feature do modelo | 0 -> 1 |  |
| valor_pago | pedidos_tratados (prepare_data.py) | não pessoal | interno | auxiliar (qualidade/linhagem, não é feature) | - | só para a regra CON-05 |
| qtd_pagamentos | pedidos_tratados (prepare_data.py) | não pessoal | interno | auxiliar (qualidade/linhagem, não é feature) | - |  |
| tipo_pagamento | pedidos_tratados (prepare_data.py) | não pessoal | interno | feature do modelo | nulo imputado pela moda |  |
| pos_status | pedidos_tratados (prepare_data.py) | não pessoal | interno | removida — vazamento | removida no treino |  |
| pos_data_aprovacao | pedidos_tratados (prepare_data.py) | não pessoal | interno | removida — vazamento | removida no treino |  |
| pos_data_envio_transportadora | pedidos_tratados (prepare_data.py) | não pessoal | interno | removida — vazamento | removida no treino |  |
| pos_data_entrega_cliente | pedidos_tratados (prepare_data.py) | não pessoal | interno | construção do alvo | removida no treino | só para o alvo e análise de erros |
| atrasado | pedidos_tratados (prepare_data.py) | não pessoal | interno | alvo | data(entrega) > data(estimada) | variante B |
| prazo_prometido_dias | Pipeline (ml/olist_features.py) | não pessoal | interno | feature derivada (calculada no Pipeline) | calculada a partir das colunas de entrada | generalização/derivação permitida no momento da compra |
| dia_semana_compra | Pipeline (ml/olist_features.py) | não pessoal | interno | derivada — fora do modelo | calculada a partir das colunas de entrada | removida do modelo: a validação temporal mostrou que faz o modelo decorar meses específicos e piora a previsão do futuro (ml/validacao_temporal.py) |
| mes_compra | Pipeline (ml/olist_features.py) | não pessoal | interno | derivada — fora do modelo | calculada a partir das colunas de entrada | removida do modelo: a validação temporal mostrou que faz o modelo decorar meses específicos e piora a previsão do futuro (ml/validacao_temporal.py) |
| mesma_uf | Pipeline (ml/olist_features.py) | não pessoal | interno | feature derivada (calculada no Pipeline) | calculada a partir das colunas de entrada | generalização/derivação permitida no momento da compra |
| regiao_cliente | Pipeline (ml/olist_features.py) | pessoal | interno | feature derivada (calculada no Pipeline) | calculada a partir das colunas de entrada | generalização/derivação permitida no momento da compra |
| regiao_vendedor | Pipeline (ml/olist_features.py) | não pessoal | interno | feature derivada (calculada no Pipeline) | calculada a partir das colunas de entrada | generalização/derivação permitida no momento da compra |
| distancia_uf_km | Pipeline (ml/olist_features.py) | não pessoal | interno | feature derivada (calculada no Pipeline) | calculada a partir das colunas de entrada | generalização/derivação permitida no momento da compra |
| frete_sobre_valor | Pipeline (ml/olist_features.py) | não pessoal | interno | feature derivada (calculada no Pipeline) | calculada a partir das colunas de entrada | generalização/derivação permitida no momento da compra |
