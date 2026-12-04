# Governança de Dados — Sistema de Risco de Atraso na Entrega (Olist, Variante B)

> **Versão dos dados:** `dados-v1.0.0` · **Responsável pelo documento:** Data Steward do projeto (Italo) ·
> **Revisão:** a cada nova versão de dados ou modelo.
>
> Os números deste documento vêm dos arquivos gerados por código, citados em cada seção
> (`reports/*.csv`, `reports/relatorio_qualidade.md`, `docs/catalogo_dados.csv`). Para reproduzir:
> `python ml/prepare_data.py && python ml/quality_rules.py && python ml/catalogo.py && python ml/privacidade.py`.

## Sumário
1. [Finalidade e escopo](#1-finalidade-e-escopo)
2. [Fonte, licença e localização dos dados](#2-fonte-licença-e-localização-dos-dados)
3. [Junção e tratamento das armadilhas](#3-junção-e-tratamento-das-armadilhas-do-olist)
4. [Catálogo e dicionário](#4-catálogo-e-dicionário-de-dados)
5. [Classificação LGPD e confidencialidade](#5-classificação-lgpd-e-confidencialidade)
6. [Proteção de dados pessoais](#6-proteção-de-dados-pessoais)
7. [Qualidade de dados (inclusive na API)](#7-qualidade-de-dados)
8. [Papéis e responsabilidades](#8-papéis-e-responsabilidades)
9. [Matriz de acesso e controles de segurança](#9-matriz-de-acesso-papéis--recursos)
10. [Direitos do titular e revisão de decisão automatizada (art. 20)](#10-direitos-do-titular-e-revisão-de-decisão-automatizada-lgpd-art-20)
11. [Retenção e descarte](#11-retenção-e-descarte)

---

## 1. Finalidade e escopo

**Finalidade (LGPD art. 6º, I):** estimar, no momento da compra, o risco de um pedido ser entregue
depois da data prometida, para que a logística e o atendimento ajam antes (priorizar envio, avisar o
cliente). O sistema é **apoio à decisão**: não bloqueia compra, não muda preço e não nega serviço.

**Fora da finalidade (usos indevidos):** avaliar ou punir clientes; criar perfil de consumo de
pessoas; ranquear vendedores para descredenciamento sem revisão humana; qualquer uso comercial (a
licença da base proíbe).

**Hipótese de tratamento (art. 7º):** em um cenário real, **legítimo interesse** do controlador
(art. 7º, IX) na execução do contrato de entrega, com teste de balanceamento: o tratamento beneficia o
próprio titular (entrega no prazo/aviso proativo), usa dados que ele já forneceu para a compra e é
minimizado (sem CEP, sem coordenadas, sem texto livre). No contexto acadêmico, os dados são públicos e
licenciados (CC BY-NC-SA 4.0).

## 2. Fonte, licença e localização dos dados

| Item | Valor |
|---|---|
| Fonte | *Brazilian E-Commerce Public Dataset by Olist* (Kaggle, `olistbr/brazilian-ecommerce`) |
| Citação | Olist; Sionek, A. *Brazilian E-Commerce Public Dataset by Olist*. Kaggle, 2018. DOI 10.34740/KAGGLE/DSV/195341 |
| Licença | CC BY-NC-SA 4.0: atribuição obrigatória, uso não comercial, derivados sob a mesma licença |
| Integridade | SHA-256 de cada CSV em `reports/linhagem_dados.json`; `data/download_data.py` confere |
| Dados no Git | **não**: `data/raw/` e `data/processed/` estão no `.gitignore`; só os scripts são versionados |

**Onde os dados da aplicação ficam (banco operacional):**

| Item | Decisão |
|---|---|
| Banco | PostgreSQL gerenciado no **Supabase**, usado *apenas* como Postgres hospedado |
| Região | **São Paulo (`sa-east-1`)**: os dados ficam no Brasil e não há transferência internacional (LGPD art. 33) |
| Acesso | só o back-end Spring conecta, por JDBC no *connection pooler*, com `sslmode=require` |
| Criptografia em trânsito | TLS em navegador ↔ back-end (HTTPS no deploy) e em back-end ↔ Supabase (`sslmode=require`); back-end ↔ model-service só na rede interna do Docker, sem porta publicada |
| Criptografia em repouso | Supabase criptografa disco e backups (AES-256); senhas guardadas como hash **BCrypt**; IDs de pedido/cliente pseudonimizados (HMAC-SHA256) |
| Credenciais | URL, usuário e senha do banco, segredo do JWT e salt da pseudonimização ficam **só no `.env`** (fora do Git). O repositório tem apenas `.env.example` com valores fictícios |
| Recursos do Supabase **não usados** | Supabase Auth, API REST automática (PostgREST), SDK no front-end e Row Level Security. Autenticação, autorização e regras de negócio ficam no Spring, onde são auditáveis |

## 3. Junção e tratamento das armadilhas do Olist

**Unidade:** pedido (`order_id`). Itens, pagamentos e avaliações têm várias linhas por pedido e são
**agregados antes** da junção (`ml/prepare_data.py`), senão um pedido com 3 itens e 2 pagamentos viraria 6 linhas.

| Agregação | Regra | Por quê |
|---|---|---|
| itens → `qtd_itens`, `valor_produtos`, `valor_frete`, `peso_total_g`, `volume_total_cm3` | contagem e somas | o pacote inteiro é o que a transportadora leva |
| itens → `qtd_vendedores` | vendedores distintos | mais vendedores = mais envios a coordenar |
| itens → `categoria_principal`, `uf_vendedor` | do **item mais caro** | é o que mais pesa na experiência; "mais frequente" empata em pedidos de 2 itens |
| pagamentos → `tipo_pagamento` | tipo com **maior valor somado** | é o meio "de verdade" num pedido cartão + voucher |
| pagamentos → `parcelas` | máximo; 1 se o meio principal não é cartão | só cartão de crédito parcela |
| clientes → `uf_cliente` | pelo `customer_id` do pedido | o CEP e a cidade são descartados (seção 6) |

**Passos do tratamento** (`reports/tratamento_passos.csv`):

| Passo | Ação | Linhas afetadas | Restantes |
|---|---|---:|---:|
| 0 | junção no nível pedido | 0 | 99.441 |
| 1 | remove status final ≠ `delivered` | 2.963 | 96.478 |
| 2 | remove `delivered` sem data de entrega | 8 | 96.470 |
| 3 | remove pedidos sem itens | 0 (já saíram no passo 1) | 96.470 |
| 4 | janela temporal 2017-01-01 a 2018-08-31 | 267 | **96.203** |
| 5a/5b | datas fora de ordem: **mantidas e sinalizadas** | 165 / 19 | 96.203 |
| 6 | parcelas 0 → 1 | 2 | |
| 6b | parcelas → 1 quando o meio principal não é cartão | 206 | |
| 8 | peso 0 g → nulo (imputado no Pipeline) | 6 | |
| 9 | categoria nula → `sem_categoria` | 1.356 | |
| 11 | pseudonimização (HMAC) de pedido, cliente e vendedor | 96.203 | |
| 12 | remoção de CEP, cidade e de todo dado de avaliação | (colunas) | |

**Armadilhas e decisão tomada** (contagens nos CSVs brutos, `reports/armadilhas_olist.csv`):

| Armadilha | Ocorrências | Tratamento | Justificativa |
|---|---:|---|---|
| Pedidos com mais de uma avaliação | 547 | tabela de avaliações **inteira removida** (na junção bruta, guarda-se a mais recente por `review_answer_timestamp` só para documentar) | na variante B a avaliação é posterior à entrega: **vazamento** |
| `review_id` repetido (avaliação ligada a vários pedidos) | 1.603 linhas | `review_id` não é chave; a chave é `order_id` | idem |
| Pedidos sem avaliação | 768 | sem efeito (o alvo B vem das datas) | — |
| Status `canceled` / `unavailable` | 625 / 609 | fora da população | nunca entregues: não existe "atrasou?" |
| Em andamento (shipped, invoiced, processing, created, approved) | 1.729 | fora da população | desfecho desconhecido; rotular como 0 ensinaria que "não chegou" = "no prazo" |
| `delivered` sem data de entrega | 8 | removidos | sem alvo |
| Não entregue mas com data de entrega | 6 | removidos (saem com o status) | inconsistência |
| Envio à transportadora **antes** da compra | 166 | mantidos, sinalizados | a coluna é vazamento e não entra no modelo; o alvo usa entrega × estimada, e entrega ≥ compra vale em 100% |
| Entrega ao cliente antes do envio | 23 | mantidos, sinalizados | idem |
| Aprovação nula | 160 | coluna não usada | decisão no momento da compra |
| Produtos sem categoria | 610 | `sem_categoria` | a ausência é informação (cadastro incompleto); imputar pela moda esconderia isso |
| Categorias sem tradução | 2 (`pc_gamer`, `portateis_cozinha_e_preparadores_de_alimentos`) | tradução manual em `config.py` | a feature usa o nome em português, e a tradução serve ao catálogo |
| Produtos sem peso/dimensões / peso 0 g | 2 / 4 | nulo → mediana no Pipeline | produto físico não pesa 0 g |
| Geolocation: prefixos de CEP com várias linhas | 17.972 prefixos (até 746 pares lat/long distintos num prefixo) | **lat/long não usados**; só a **mediana por UF** (centroide) | juntar por CEP multiplicaria linhas e localizaria pessoas |
| Geolocation: grafias de cidade diferentes no mesmo prefixo | 8.556 prefixos | cidade não usada | ex.: niteroi/niterói |
| Geolocation: pontos fora do Brasil | 42 | descartados do centroide | erro de acurácia |
| Parcelas = 0 / tipo `not_defined` | 2 / 3 | 0 → 1; `not_defined` → nulo (imputado) | fora do domínio |
| Pessoa com mais de um pedido | 2.997 clientes | `customer_unique_id` pseudonimizado; **não** é feature | `customer_id` muda por pedido: a pessoa é o `customer_unique_id` |

**Janela temporal:** 2016 tem só 329 pedidos e meses vazios (fase de implantação). Em set–out/2018
quase todos os pedidos ainda estavam em trânsito na data da extração, e manter apenas os já entregues
**subestimaria** os atrasos (viés de censura). Por isso a janela é jan/2017 a ago/2018.

## 4. Catálogo e dicionário de dados

Gerado por `ml/catalogo.py`: **`docs/catalogo_dados.csv`** (abre no Excel) e **`docs/catalogo_dados.md`**.
O script falha se alguma coluna de algum CSV não estiver documentada, então o catálogo nunca fica incompleto.

São **85 colunas**: 52 brutas das 9 tabelas, 25 da base tratada e 8 derivadas no Pipeline. Para cada uma o catálogo traz:
`coluna · origem (tabela) · descrição · tipo · valores válidos · responsável · % faltantes (calculado) ·
classificação LGPD · confidencialidade · uso no projeto · tratamento · justificativa`.

**Colunas que o modelo usa** (13 de entrada + 8 derivadas):

| Coluna | Origem | Faltantes | LGPD | Por que é necessária |
|---|---|---:|---|---|
| `data_compra` (só para calcular o prazo) | orders.order_purchase_timestamp | 0% | pessoal | junto com a data prometida forma o prazo prometido; mês e dia da semana são calculados mas **ficam fora do modelo** (a validação temporal mostrou que pioram a previsão de meses futuros, ver `docs/model_card.md` §5.1) |
| `data_estimada_entrega` → `prazo_prometido_dias` | orders.order_estimated_delivery_date | 0% | não pessoal | o prazo prometido define o que é "atraso" e é mostrado no checkout |
| `uf_cliente` → `regiao_cliente` | customers.customer_state | 0% | pessoal | sinal mais forte disponível na compra (Nordeste 12,8% × Sul 5,9% de atraso) |
| `uf_vendedor` → `regiao_vendedor` | sellers.seller_state | 0% | não pessoal | origem do envio |
| `mesma_uf`, `distancia_uf_km` | derivadas das UFs + centroides | 0% | não pessoal | mesma UF: 4,5% de atraso; acima de 2.000 km: 11,7% |
| `categoria_principal` | products | 0% | não pessoal | logística diferente por tipo de produto |
| `qtd_itens`, `qtd_vendedores` | order_items | 0% | não pessoal | complexidade do envio |
| `valor_produtos`, `valor_frete`, `frete_sobre_valor` | order_items | 0% | não pessoal | frete reflete distância/peso |
| `peso_total_g`, `volume_total_cm3` | products | 0,023% / 0,017% | não pessoal | define modal e manuseio |
| `tipo_pagamento`, `parcelas` | order_payments | 0% | não pessoal | boleto atrasa a aprovação e, portanto, o início do envio |

Os percentuais de faltantes vêm de `docs/catalogo_dados.csv` (base tratada).

## 5. Classificação LGPD e confidencialidade

**Critérios:**

| Dimensão | Nível | Critério |
|---|---|---|
| LGPD (art. 5º) | **pessoal** | identifica ou torna identificável uma pessoa natural, sozinho ou combinado (inclui o **vendedor**, que pode ser MEI/pessoa física) |
| | **pessoal sensível** | categorias do art. 5º, II (saúde, religião, origem racial, vida sexual, biometria...) |
| | **não pessoal** | atributo de produto ou de processo logístico, sem pessoa associada |
| Confidencialidade | **público** | já publicado (catálogo de categorias) |
| | **interno** | operacional, sem pessoa associada |
| | **confidencial** | ligado a pessoa, mas generalizado ou pseudonimizado |
| | **restrito** | permite localizar ou identificar diretamente (CEP, lat/long, comentário livre, `customer_unique_id` original, o salt) |

**Resultado (85 colunas, `docs/catalogo_dados.csv`):**

| LGPD \ Confidencialidade | público | interno | confidencial | restrito | total |
|---|---:|---:|---:|---:|---:|
| não pessoal | 5 | 50 | 0 | 0 | 55 |
| pessoal | 0 | 1 | 21 | 7 | 29 |
| pessoal sensível | 0 | 0 | 0 | 1 | 1 |

O único atributo **pessoal sensível** é `review_comment_message`: o texto livre pode conter dados de
saúde, nome, telefone ou endereço. Ele é **removido** (além de ser vazamento).

> **Atenção:** um atributo "não pessoal" (ex.: valor do frete) **passa a ser dado pessoal quando
> ligado a um cliente identificável**. Por isso o vínculo pedido → cliente é pseudonimizado e o
> acesso ao registro é restrito por perfil (seção 9).

## 6. Proteção de dados pessoais

### 6.1 Quase-identificadores encontrados

| Quase-identificador | Sozinho | Combinado | Decisão |
|---|---|---|---|
| `customer_unique_id` | identificador direto da pessoa | — | **pseudonimização** HMAC-SHA256 com salt; não é feature |
| CEP (prefixo) + cidade + UF | prefixo de 5 dígitos ≈ bairro | com data da compra, 99% dos pedidos ficam únicos | **remoção** de CEP e cidade; **generalização** para UF e região |
| lat/long (geolocation) | localização física | — | **remoção**; usado só agregado (mediana por UF) |
| data/hora exata da compra | fraco | com CEP: 99,45% únicos | o modelo usa só o **prazo** (diferença entre datas); na exportação, **mês/ano** |
| vendedor (`seller_id`, CEP, cidade) | vendedor pode ser pessoa física (MEI, endereço residencial) | — | pseudonimização do id; **remoção** de CEP e cidade; UF mantida |
| comentário livre da avaliação | pode conter nome, telefone, endereço, saúde | — | **remoção** (também é vazamento) |
| valor do pedido | fraco | com UF + mês + categoria: 13% únicos | **faixas** de valor na exportação, sem categoria |

### 6.2 Risco medido (k-anonimato)

Para cada combinação de quase-identificadores, % de pedidos **únicos** (k = 1), ou seja, reidentificáveis
por quem conhece esses atributos da pessoa. A população é a mesma antes e depois: 96.203 pedidos
(`reports/privacidade_k_anonimato.csv`).

| Momento | Quase-identificadores | % únicos (k=1) | % em grupos com k < 5 |
|---|---|---:|---:|
| antes | CEP + cidade + UF | 3,21% | 18,75% |
| antes | CEP + data/hora exata da compra | **99,45%** | 100% |
| antes | cidade + dia da compra + categoria | 81,82% | 96,70% |
| antes | `customer_unique_id` | 93,87% | 99,88% |
| depois | UF | 0% | 0% |
| depois | UF + mês + dia da semana | 0,18% | 1,28% |
| depois | UF + dia da compra (banco da aplicação) | 3,12% | 12,75% |
| depois | UF + mês/ano + categoria + faixa de valor | 13,39% | 34,19% (**rejeitado para exportação**) |
| depois | **região + mês/ano + faixa de valor** (exportação adotada) | **0,01%** | 0,16% |

O modelo final nem usa mês ou dia da semana: as features temporais se resumem ao **prazo prometido em dias**, que não aponta para um dia do calendário.

**Risco residual aceito:** o banco da aplicação guarda a data exata da compra, que é necessária para
calcular o prazo prometido e para a auditoria. Isso é mitigado por **controle de acesso** (só o
back-end lê o banco; o operador só vê os próprios registros) e pela exportação mascarada, não por remoção.

### 6.3 Técnicas aplicadas e princípios da LGPD

| Técnica | Onde | Princípio (art. 6º) |
|---|---|---|
| **Remoção** | CEP, cidade, lat/long, comentário, título e nota da avaliação, dados de anúncio (tamanho do nome/descrição, fotos) | **necessidade**: o mínimo para a finalidade. Os dados de anúncio não têm relação plausível com atraso de entrega |
| **Generalização** | CEP → UF → região; data/hora → prazo em dias (no modelo) e mês/ano (na exportação); lat/long → centroide da UF → distância entre UFs | **necessidade** e **adequação** |
| **Faixas** | valor do pedido na exportação (até 50, 50–100, 100–200, 200–500, 500–1000, acima de 1000); escore de risco → faixa de risco baixo/médio/alto na interface | **necessidade** e **transparência** (o usuário recebe uma faixa compreensível) |
| **Pseudonimização** | `order_id`, `customer_unique_id`, `seller_id` → HMAC-SHA256(salt, id), truncado em 64 bits | **segurança**: os IDs do Olist são públicos, e um SHA-256 sem segredo seria revertido por dicionário. O salt fica no `.env` (fora do Git). O art. 13 §4º da LGPD define pseudonimização; como a associação continua possível para quem tem o segredo, o dado **continua sendo pessoal** (o art. 12 só exclui da lei o dado **anonimizado**) |
| **Finalidade** | o modelo só prevê atraso; a interface exibe a finalidade e o aviso de apoio à decisão | **finalidade** e **transparência** |
| **Não discriminação** | UF/região entram como fator **logístico** (distância, malha de transporte), não como atributo da pessoa; o efeito por região é monitorado na análise de erros (fase 2) | **não discriminação** (art. 6º, IX) |

**Por que UF do cliente pode ficar no modelo:** é dado pessoal, mas sozinha não identifica ninguém
(k mínimo = 40 na base) e é o sinal logístico mais forte disponível na compra. Removê-la reduziria a
utilidade para a finalidade declarada. A **justificativa de cada atributo mantido** está na seção 4.

## 7. Qualidade de dados

Regras em **`ml/quality_rules.py`**. Relatório completo: **`reports/relatorio_qualidade.md`** e
`reports/qualidade_regras.csv`. "Antes" = junção bruta (99.441 pedidos); "depois" = base tratada (96.203).

| ID | Dimensão | Regra | Violações antes | Depois |
|---|---|---|---:|---:|
| ACU-01 | acurácia | valor dos produtos > 0 | 0 | 0 |
| ACU-02 | acurácia | frete ≥ 0 | 0 | 0 |
| ACU-03 | acurácia | parcelas entre 1 e 24 | 2 | 0 |
| ACU-04/05 | acurácia | UF do cliente/vendedor válida (27 UFs) | 0 | 0 |
| ACU-06 | acurácia | peso total > 0 g | 6 | 0 |
| ACU-07 | acurácia | volume total > 0 | 0 | 0 |
| ACU-08 | acurácia | tipo de pagamento no domínio | 3 | 0 |
| ACU-09 | acurácia | categoria pertence ao catálogo (74 valores) | 0 | 0 |
| ACU-10 | acurácia | qtd. de itens entre 1 e 50 | 0 | 0 |
| ACU-11 | acurácia | valores dentro de limites plausíveis | 0 | 0 |
| COM-01 | completude | campos obrigatórios preenchidos | 2.191 | 0 |
| COM-02 | completude | peso e volume preenchidos | 791 | 22 ¹ |
| CON-01 | consistência | data estimada > data da compra | 0 | 0 |
| CON-02 | consistência | prazo prometido entre 1 e 180 dias | 0 | 0 |
| CON-03 | consistência | qtd. vendedores ≤ qtd. itens | 0 | 0 |
| CON-04 | consistência | parcelamento só no cartão de crédito | 213 | 0 |
| CON-05 | consistência | valor pago = produtos + frete (± R$ 1) | 250 | 242 ² |
| CON-06 | consistência | `delivered` ⇔ existe data de entrega | 14 | 0 |
| CON-07 | consistência | compra ≤ envio ≤ entrega | 188 | 184 ³ |
| TEM-01 | tempestividade | compra dentro da janela confiável | 349 | 0 |
| TEM-02 | tempestividade | data da compra não está no futuro | 0 | 0 |
| TEM-03 | tempestividade | desfecho conhecido na data da extração | 2.965 | 0 |
| UNI-01 | unicidade | um registro por pedido | 0 | 0 |

¹ Imputado pela **mediana** no Pipeline (robusta a extremos); na API o campo é obrigatório.
² Em 226 dos 242 casos o cliente pagou **mais**, com mediana de 6 parcelas contra 2 no geral: são **juros
do parcelamento**, não erro. `valor_pago` não entra no modelo.
³ Envolve só a data de envio à transportadora, que é vazamento e não é usada.

Há ainda 12 regras nas **tabelas brutas** (unicidade de `review_id`, FKs, lat/long dentro do Brasil,
pagamento > 0, categoria com tradução...). Elas estão no relatório completo.

### 7.1 Regras de caso individual: Python × API Java (lado a lado)

Estas regras valem para **um pedido** e por isso são exigidas também no back-end (fase 4), no DTO de
entrada com Bean Validation. Violação → **400** com a lista de campos; categoria fora do catálogo → **422**.
A lista abaixo é gerada a partir de `ml/quality_rules.py` (campo `api`), então as duas pontas usam os mesmos limites de `ml/config.py`.

| ID | Regra (Python, `quality_rules.py`) | Equivalente na API (`AnaliseRequest`) |
|---|---|---|
| ACU-01 | valor dos produtos > 0 | `valorProdutos`: `@NotNull @Positive` |
| ACU-02 | valor do frete ≥ 0 | `valorFrete`: `@NotNull @PositiveOrZero` |
| ACU-03 | parcelas entre 1 e 24 | `parcelas`: `@NotNull @Min(1) @Max(24)` |
| ACU-04 | UF do cliente é uma das 27 | `ufCliente`: `@NotNull` enum `Uf` |
| ACU-05 | UF do vendedor é uma das 27 | `ufVendedor`: `@NotNull` enum `Uf` |
| ACU-06 | peso total > 0 | `pesoTotalG`: `@NotNull @Positive` |
| ACU-07 | volume total > 0 | `volumeTotalCm3`: `@NotNull @Positive` |
| ACU-08 | tipo de pagamento no domínio | `tipoPagamento`: `@NotNull` enum `TipoPagamento` |
| ACU-09 | categoria no catálogo | `categoriaPrincipal`: `@NotBlank` + validação contra a lista do `input_schema.json` → 422 |
| ACU-10 | qtd. de itens entre 1 e 50 | `qtdItens`: `@NotNull @Min(1) @Max(50)` |
| ACU-11 | limites plausíveis | `@DecimalMax`/`@Max` nos 4 campos numéricos |
| COM-01/02 | obrigatórios preenchidos | `@NotNull`/`@NotBlank` |
| CON-01 | data estimada > compra | `@AssertTrue isDataEstimadaPosteriorACompra()` |
| CON-02 | prazo entre 1 e 180 dias | `@AssertTrue isPrazoPlausivel()` |
| CON-03 | vendedores ≤ itens | `@AssertTrue isVendedoresAteItens()` |
| CON-04 | parcelas > 1 só no crédito | `@AssertTrue isParcelamentoSoNoCredito()` |
| TEM-02 | compra não está no futuro | `dataCompra`: `@NotNull @PastOrPresent` |

O **model-service** (fase 3) valida a mesma entrada pelo `input_schema.json`, uma segunda barreira caso alguém chame o serviço sem passar pelo back-end.

## 8. Papéis e responsabilidades

### 8.1 Papéis de governança (cenário real: o marketplace)

| Papel | Quem seria | Responsabilidades | No projeto (simulação) |
|---|---|---|---|
| **Data Owner** | Diretor(a) de Operações/Logística | decide **para que** os dados de pedidos são usados; aprova acessos e a finalidade do modelo; aceita os riscos residuais (ex.: data exata no banco) | Nicolas |
| **Data Steward** | Analista de governança de dados de cada domínio (Logística, Atendimento/CRM, Catálogo, Financeiro, Dados do Modelo) | mantém o catálogo, as definições (ex.: "o que é atraso"), as regras de qualidade e a classificação; aprova mudanças de esquema | Italo (Logística e Dados do Modelo); Frazão (Catálogo e Financeiro); Atendimento/CRM: Italo e Frazão (co-stewards). Mudanças de esquema desse domínio exigem aprovação dos dois e, em caso de impasse, decide o Data Owner (Nicolas) |
| **Data Custodian** | Time de infraestrutura/engenharia de dados | opera o banco (Supabase), backups, criptografia, rotação de credenciais e do salt, logs; **não** decide uso | João |

### 8.2 Agentes de tratamento da LGPD (art. 5º, VI a VIII; arts. 37–41)

| Agente | Quem | Responsabilidades |
|---|---|---|
| **Controlador** | o **marketplace** (pessoa jurídica que decide finalidade e meios) | define a finalidade e a base legal; mantém o registro das operações (art. 37); atende os titulares; responde por incidentes (art. 48: comunicar à ANPD e aos titulares) |
| **Operador** | **Supabase** (hospeda o banco por ordem do controlador) e, se terceirizado, o provedor do serviço de ML | trata dados só conforme as instruções do controlador (art. 39); garante segurança; não usa os dados para fins próprios |
| **Encarregado (DPO)** | pessoa indicada pelo controlador | canal com titulares e com a ANPD (art. 41); orienta a equipe; recebe os pedidos de revisão de decisão automatizada encaminhados pelos titulares |

> Na **simulação acadêmica**, o grupo atua como controlador; o encarregado indicado é o Italo, e o
> contato fica na tela de Privacidade do sistema.

**Cenário real:** um cliente liga dizendo que foi "marcado como risco".
1. O operador de atendimento registra uma **solicitação de revisão** (fase 4).
2. O gestor (com o Steward de Logística, se preciso) analisa.
3. O encarregado responde ao titular.
4. O Data Owner decide se o caso indica problema no modelo (ex.: viés por região) e se o uso precisa mudar.

## 9. Matriz de acesso (papéis × recursos)

Perfis do sistema: **OPERADOR** (atendimento e logística) e **GESTOR** (gestor/auditor). Aplicado no
back-end com Spring Security (`SecurityFilterChain` + `@PreAuthorize`) **e** filtrando por dono nas
consultas. O front-end só esconde botões, e quem garante o acesso é o back-end.

| Recurso / ação | Anônimo | OPERADOR | GESTOR |
|---|:-:|:-:|:-:|
| Login | ✅ | ✅ | ✅ |
| Criar análise (submeter pedido) e executar predição | ❌ 401 | ✅ | ✅ |
| Ver/editar/excluir **seus próprios** registros e predições | ❌ | ✅ | ✅ |
| Ver registros/predições **de outros usuários** | ❌ | ❌ **403/404** | ✅ |
| Solicitar revisão humana de uma predição | ❌ | ✅ (das suas) | ✅ |
| Analisar/decidir revisão | ❌ | ❌ 403 | ✅ |
| Histórico geral, auditoria e dashboard | ❌ | ❌ 403 | ✅ |
| Exportar CSV (mascarado) | ❌ | ❌ 403 | ✅ |
| Documentação do modelo (model card do usuário) e aviso de privacidade | ✅ (público) | ✅ | ✅ |
| `GET /model-info` (versão, métricas) via back-end | ❌ | ✅ | ✅ |
| Gerenciar usuários | ❌ | ❌ 403 | ✅ |
| Acessar o banco diretamente | ❌ | ❌ | ❌ (só o back-end, credencial do `.env`) |
| Acessar o model-service diretamente | ❌ | ❌ | ❌ (rede interna, sem porta pública) |

> Quando um operador pede um registro de outro usuário, a API responde **404** (e não 403) nas
> consultas por id, para não revelar que aquele id existe. A decisão está documentada em `docs/api.md`.

### 9.1 Controles de segurança

| Controle | Implementação |
|---|---|
| Autenticação | e-mail + senha; senha com **BCrypt** (hash lento e com salt por usuário); **JWT** assinado (HS256) com expiração curta |
| Autorização | perfis OPERADOR/GESTOR no token; regras no back-end; filtro por dono nas consultas |
| Criptografia em trânsito | HTTPS no deploy; `sslmode=require` até o Supabase; model-service só na rede interna |
| Criptografia em repouso | criptografia de disco do Supabase (AES-256); BCrypt nas senhas; HMAC nos IDs |
| Segredos | só no `.env` (git-ignorado): URL/senha do banco, segredo JWT, salt. O repositório tem apenas `.env.example` |
| **Logs de acesso** | tabela `log_auditoria`: quem (usuário), o quê (ação + recurso + id), quando, IP e resultado. É **append-only** (sem endpoint de edição ou exclusão) e só o GESTOR consulta |
| Histórico imutável | cada predição é uma **nova linha**; não existe UPDATE nem DELETE em `predicao` |
| **DLP: o que nunca sai da API** | hash de senha, segredo JWT, salt, connection string, `cliente_id` pseudonimizado, stack trace (o `@RestControllerAdvice` devolve mensagem genérica) |
| **DLP: mascaramento na exportação** | CSV do gestor sai com **região** (não UF), **mês/ano** (não data), **faixa de valor** (não valor), faixa de risco e escore de risco arredondado; e-mail do usuário mascarado (`ma***@dominio`); sem IDs de pedido/cliente. Escolha validada pelo k-anonimato (seção 6.2) |
| Validação de entrada | Bean Validation com as regras da seção 7.1 + schema no model-service |
| Rate limiting (extra) | limite de requisições de login e predição por usuário/IP |

## 10. Direitos do titular e revisão de decisão automatizada (LGPD art. 20)

**O que diz o art. 20:** o titular tem direito a solicitar a **revisão de decisões tomadas unicamente
com base em tratamento automatizado** que afetem seus interesses, e o controlador deve fornecer, quando
solicitado, **informações claras sobre os critérios e procedimentos** usados (§1º).

**Como o sistema atende:**

| Pergunta | Resposta no sistema |
|---|---|
| A decisão é "unicamente automatizada"? | Não por desenho: a saída é uma **faixa de risco** para um humano decidir (o aviso aparece na tela de resultado). Mesmo assim, oferecemos a revisão |
| Quem pede | o operador, por iniciativa própria ou a pedido do cliente/vendedor (via atendimento ou encarregado), pelo botão **"Solicitar revisão humana"** |
| Quem analisa | um usuário **GESTOR** diferente de quem pediu a revisão e de quem fez a análise (422 se tentar) |
| Prazo | **15 dias** a partir da solicitação, por analogia ao prazo do art. 19, II (a lei não fixa prazo para o art. 20). Solicitações pendentes há mais de 15 dias aparecem destacadas na auditoria |
| Como fica registrado | tabela `solicitacao_revisao`: predição, solicitante, motivo, data, status (PENDENTE → EM_ANALISE → CONCLUIDA), revisor, decisão, justificativa e data da decisão. A predição original **não é alterada** (histórico imutável); a revisão é um registro novo ligado a ela |
| Critérios explicados | cada predição guarda os **principais fatores** em linguagem simples; o model card do usuário explica dados, métricas e limitações |
| Outros direitos (art. 18) | acesso, correção, eliminação e informação sobre compartilhamento: pedidos ao encarregado (contato na tela de Privacidade) |

## 11. Retenção e descarte

> **O que está implementado:** só a exclusão lógica (soft delete) do registro de análise e a desativação de contas.
> Os prazos abaixo são **política declarada; rotina de descarte não implementada**: não há tarefa agendada, expurgo
> nem exclusão física no código. No PostgreSQL, o trigger `bloquear_alteracao` recusa `DELETE` em `predicao` e
> `log_auditoria`, o que uma rotina futura precisaria tratar.

| Dado | Prazo | Justificativa | Descarte |
|---|---|---|---|
| Registro de análise + predições | **5 anos** após a compra | prazo de prescrição de reparação por dano ao consumidor (CDC art. 27); permite defender a decisão e auditar o modelo | exclusão lógica (soft delete) imediata a pedido (implementada); exclusão física após o prazo: política declarada; rotina de descarte não implementada |
| Solicitações de revisão | 5 anos | idem, prova do atendimento ao art. 20 | política declarada; rotina de descarte não implementada |
| Logs de acesso (`log_auditoria`) | **6 meses** no mínimo, até 5 anos | Marco Civil da Internet art. 15 (6 meses para registros de acesso a aplicações); prazo maior para investigar incidentes | política declarada; rotina de descarte não implementada |
| Contas de usuário | enquanto houver vínculo + 6 meses | trilha de auditoria | desativação (implementada); anonimização posterior do e-mail: política declarada; rotina de descarte não implementada |
| Dados de treino (`data/processed`) | enquanto o modelo estiver em produção + 1 versão | reprodutibilidade/linhagem | política declarada; rotina de descarte não implementada (previsto: excluir o parquet e manter o hash na linhagem) |

Linhagem completa (dado bruto → tratado → treino → modelo → predição, com versões): **`docs/linhagem.md`**.
