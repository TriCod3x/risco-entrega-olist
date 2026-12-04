# Model Card — Risco de atraso na entrega (Olist, Variante B)

> Gerado por `ml/evaluate.py` a partir das métricas calculadas. Não edite à mão: rode
> `python ml/train.py && python ml/evaluate.py`.

| Campo | Valor |
|---|---|
| Versão do modelo | **modelo-v1.0.0** |
| Data do treino | 2026-11-26T00:39:54 |
| Algoritmo | Gradient Boosting (HistGradientBoostingClassifier) dentro de um Pipeline scikit-learn (derivação de features → ColumnTransformer → classificador) |
| Versão dos dados | dados-v1.0.0 (SHA-256 `58dfbcc9819724b0…`) |
| Artefatos | `model-service/artifacts/model.joblib`, `metadata.json`, `input_schema.json` |
| Responsáveis | Frazão (modelagem), Italo (dados) — ver README |

## 1. Finalidade
Calcular, **no momento da compra**, um escore de risco (ordenação) de o pedido ser entregue **em dia posterior à data
prometida ao cliente**, e traduzi-lo em uma faixa de risco (baixo, médio, alto) para que a **logística**
priorize o envio e o **atendimento** avise o cliente antes de ele reclamar.

É **apoio à decisão**: um humano decide o que fazer. Qualquer predição pode ser revista por um gestor
(LGPD art. 20).

## 2. Usos indevidos (não use para)
- avaliar, punir ou negar atendimento a **clientes** (o risco é do *pedido/rota*, não da pessoa);
- descredenciar ou penalizar **vendedores** sem análise humana;
- alterar preço ou frete cobrado do cliente;
- prever pedidos **fora do domínio**: outras plataformas, períodos muito diferentes (greve geral, pandemia), pedidos internacionais;
- uso comercial (a licença da base é CC BY-NC-SA 4.0).

## 3. Dados
- **Fonte:** Brazilian E-Commerce Public Dataset by Olist (Kaggle, CC BY-NC-SA 4.0).
- **População:** pedidos **entregues**, compras de 2017-01-01 a 2018-08-31.
- **Treino:** 2017-01-05 a 2018-03-31, 64053 pedidos, 7,98% atrasados.
- **Teste:** 2018-04-01 a 2018-08-29, 32150 pedidos, 4,42% atrasados.
  A divisão é **temporal**: o modelo é avaliado em meses que ele nunca viu, como no uso real.
- **Entradas (13, disponíveis na compra):** data_compra, data_estimada_entrega, uf_cliente, uf_vendedor, categoria_principal, qtd_itens, qtd_vendedores, valor_produtos, valor_frete, peso_total_g, volume_total_cm3, tipo_pagamento, parcelas.
- **Derivadas no Pipeline e usadas:** prazo prometido (dias), mesma UF, região do cliente e do vendedor, distância entre
  UFs, frete/valor. **Mês e dia da semana** são calculados mas ficam **fora do modelo** (seção 5).
- **Removidas por vazamento:** datas reais de entrega e de envio, aprovação, limite de postagem, status final e tudo
  de avaliações (`reports/vazamento.csv` traz a AUC que cada uma teria sozinha).
- **Removidas por privacidade:** CEP, cidade, lat/long, IDs (pseudonimizados e fora do modelo), comentários.

## 4. Qual erro custa mais e a métrica escolhida
| Erro | O que acontece | Custo |
|---|---|---|
| **Falso negativo** (atrasou, o modelo disse "baixo") | ninguém age; o cliente descobre o atraso sozinho, reclama, avalia mal | **alto** |
| Falso positivo (não atrasou, o modelo sinalizou) | um operador confere a postagem ou manda um aviso desnecessário | baixo |

- **Métrica principal: PR-AUC** (average precision). Mede a qualidade da *ordenação* de risco sem depender
  de limiar e é sensível à classe positiva rara (~7%). A ROC-AUC fica otimista com classes desbalanceadas, e a
  acurácia não serve: o Dummy acerta 95,6% no teste dizendo sempre "no prazo".
- **Métrica operacional: F2** no limiar: o recall pesa 4× a precisão, pela tabela de custos acima.

## 5. Comparação de modelos e validação
Duas validações, as duas **só no treino**:
- **StratifiedKFold** (5 dobras, `cross_validate` em várias métricas), pedido pela disciplina. F2, recall e acurácia usam o limiar padrão de 0,5.
- **Validação temporal (walk-forward)**: treina com o passado e valida no trimestre seguinte (out–dez/2017 e jan–mar/2018).
  Como a taxa de atraso muda entre trimestres, comparamos o **lift da PR-AUC** (PR-AUC ÷ taxa base; 1,0 = acaso).
  **É o critério de escolha**, porque o uso real é prever meses futuros.

| Modelo | PR-AUC estratif. (média ± dp) | ROC-AUC estratif. | F2@0,5 | Recall@0,5 | Acurácia@0,5 | **Lift PR-AUC temporal** | ROC-AUC temporal |
|---|---|---|---|---|---|---|---|
| Dummy (prior) | 0,080 ± 0,000 | 0,500 | 0,000 | 0,000 | 0,920 | **1,00** | 0,500 |
| Regressão Logística | 0,178 ± 0,014 | 0,702 | 0,375 | 0,624 | 0,675 | **1,72** | 0,656 |
| SVM linear | 0,178 ± 0,014 | 0,702 | 0,374 | 0,622 | 0,676 | **1,73** | 0,656 |
| Árvore de Decisão | 0,161 ± 0,007 | 0,691 | 0,372 | 0,662 | 0,634 | **1,54** | 0,615 |
| Random Forest | 0,198 ± 0,008 | 0,721 | 0,379 | 0,533 | 0,763 | **1,70** | 0,647 |
| Gradient Boosting | 0,203 ± 0,007 | 0,724 | 0,391 | 0,611 | 0,714 | **1,75** | 0,657 |
| Gradient Boosting (sem balancear) | 0,212 ± 0,010 | 0,727 | 0,007 | 0,005 | 0,920 | **1,70** | 0,654 |

- Todos os modelos superam o **Dummy** (lift 1,0).
- Escolhido: **Gradient Boosting (HistGradientBoostingClassifier)**, o de maior lift temporal. Gradient Boosting, Random Forest e Regressão Logística ficam
  próximos na validação temporal: o limite está na **informação disponível na compra**, não no algoritmo. O SVM linear não
  entra na escolha porque não tem `predict_proba`, de onde sai o escore de risco (ordenação) exigido pela API.

### 5.1 A lição do primeiro teste: por que a validação temporal virou o critério
Na primeira versão, o modelo usava **mês** e **dia da semana** da compra e foi escolhido só pelo StratifiedKFold (PR-AUC 0,280 no CV).
No teste, a PR-AUC caiu para **0,087** (ROC-AUC 0,667). Para entender a queda **sem usar o teste para
escolher nada**, rodamos `ml/validacao_temporal.py` **dentro do treino**:

| Conjunto de features | Lift PR-AUC no StratifiedKFold | Lift PR-AUC na validação temporal |
|---|---|---|
| todas (com mês e dia) | 3,49 | 1,46 |
| sem mês | 2,59 | 1,67 |
| **sem mês e sem dia da semana** | 2,64 | **1,70** |

(Gradient Boosting sem balancear; a Regressão Logística mostra o mesmo padrão em `reports/validacao_temporal.csv`.)

**Diagnóstico:** o StratifiedKFold embaralha meses entre as dobras, então o "mês" deixava o modelo **decorar eventos de
meses específicos** (ex.: o pico de fev–mar/2018). Isso parece ótimo na validação embaralhada e **piora** a previsão de meses
futuros. **Decisões:** (1) remover mês e dia da semana do modelo, o que também reduz quase-identificadores;
(2) escolher modelo e hiperparâmetros pela validação temporal.

**Resultado, sem exagero:** no teste, a versão final tem PR-AUC 0,084 contra 0,087 da primeira versão (praticamente
igual) e ROC-AUC 0,679 contra 0,667. O ganho principal **não** é de desempenho, e sim de **honestidade da estimativa**:
a validação temporal previu lift ≈ 1,75 e o teste deu 1,90, enquanto a validação embaralhada
prometia ≈ 3,5. Além disso, o modelo ficou mais simples e usa menos quase-identificadores. O resultado do primeiro teste está em
`reports/metricas_teste_v0_com_mes.json`, por transparência.
- **Desbalanceamento:** o mesmo Gradient Boosting foi treinado com e sem `class_weight="balanced"`. Na validação temporal (critério), o balanceado teve lift 1,746 contra 1,702; sem balancear, no limiar de 0,5, o modelo quase não prevê atraso (recall 0,005). Usamos **duas técnicas**: `class_weight="balanced"` (cada atraso pesa ~12× na perda, sem descartar nem inventar dados, ao contrário de undersampling e SMOTE) e o **ajuste do limiar** pelo custo (seção 6).
- **Busca de hiperparâmetros** (RandomizedSearchCV, 20 combinações, nas dobras temporais): PR-AUC média de 0,1943
  (padrão) para 0,1991 (ganho de 0,0048). Melhores parâmetros:
  `{'min_samples_leaf': 100, 'max_leaf_nodes': 15, 'max_iter': 400, 'max_features': 0.5, 'learning_rate': 0.02, 'l2_regularization': 1.0}`. Espaço e resultados em `reports/busca_hiperparametros.csv`.

## 6. Limiar e faixas de risco
Escolhidos nas predições da **validação temporal** dentro do treino (meses que o modelo não viu; o teste não participa):
- **Limiar = 0,445**: ponto de máximo F2. Na validação, sinaliza 47,7% dos pedidos, com
  recall de 69,7% e precisão de 16,0%. O F2 privilegia encontrar atrasos e, como o sinal
  na compra é fraco, isso significa sinalizar muitos pedidos. Por isso a faixa média pede só uma ação barata (acompanhar a postagem).
- **Corte alto = 0,644**: percentil 90 dos escores de risco (ordenação) na validação. A faixa alta reúne os **10% de pedidos de
  maior risco**, critério de **capacidade**: o contato proativo é a ação mais cara, e ~1 em cada 10 pedidos é um volume que o
  atendimento consegue contatar. Na validação, essa faixa teve precisão de 26,9%
  (2,4× a taxa base de 11,0%) e concentrou 24,5% dos atrasos.
  Critérios testados antes e descartados: precisão = 2× a base (a faixa média ficava vazia) e 4× a base (inatingível em meses de atraso alto).

| Faixa | Mensagem ao usuário |
|---|---|
| baixo (< 0,445) | Baixo risco de atraso: seguir o fluxo normal. |
| médio (0,445 a 0,644) | Risco médio de atraso: acompanhar a postagem e o rastreio. |
| alto (≥ 0,644) | Alto risco de atraso: considere priorizar o envio e avisar o cliente proativamente. |

> O `class_weight="balanced"` **infla** a escala: na validação, a média prevista foi 44,68% contra 10,97% de atrasos reais. Por isso o número é um **escore de risco** para ordenar pedidos, não a chance real de atraso. A interface mostra a **faixa** como informação principal e chama o número de "escore".

## 7. Resultados no TESTE (abr–ago/2018)
O teste foi consultado **duas vezes**: na primeira versão (seção 5.1) e nesta. **Nenhuma escolha** (features, modelo,
hiperparâmetros, limiar, faixas) usou o teste: a correção foi decidida pela validação temporal dentro do treino.

| Métrica | Modelo | Dummy (prior) |
|---|---|---|
| **PR-AUC** | **0,084** | 0,044 |
| ROC-AUC | 0,679 | 0,500 |
| F2 (no limiar) | 0,244 | 0,000 |
| Recall | 76,1% | 0,0% |
| Precisão | 6,6% | — |
| Acurácia balanceada | 0,630 | 0,500 |
| Pedidos sinalizados (médio + alto) | 51,4% | — |

Matriz de confusão no limiar: VP = 1082, FN = 339, FP = 15435, VN = 15294.

**Faixas no teste:**

| Faixa | % dos pedidos | Taxa real de atraso | Lift sobre a média | % de todos os atrasos |
|---|---|---|---|---|
| baixo | 48,6% | 2,2% | 0,49x | 23,9% |
| medio | 32,1% | 5,5% | 1,24x | 39,8% |
| alto | 19,3% | 8,3% | 1,89x | 36,4% |

A PR-AUC do teste é 1,9× a do Dummy. Em termos práticos, as faixas concentram os atrasos: o
lift mostra quantas vezes a taxa de atraso da faixa supera a média.

## 8. Explicabilidade
- **Global** (permutation importance no teste: queda da PR-AUC ao embaralhar cada campo de entrada):

| Campo | Queda na PR-AUC |
|---|---|
| data prometida (entra no prazo prometido) | 0,0389 |
| UF do cliente | 0,0208 |
| data da compra (entra no prazo prometido) | 0,0185 |
| valor do frete | 0,0053 |
| UF do vendedor | 0,0027 |
| nº de itens | 0,0014 |

- **Local** (por predição): para cada grupo de features, quanto o escore de risco (ordenação) muda se ele for trocado pelo
  valor típico do treino. A API devolve os 3 fatores de maior impacto em linguagem simples, por exemplo
  "vendedor e cliente em UFs diferentes (~2000 km) (+)". O notebook 04 compara com SHAP.

## 9. Limitações e análise de erros
- **Sinal limitado na hora da compra.** O atraso depende muito do que acontece depois (transportadora, greves,
  volume do mês). O modelo **ordena** risco; ele não garante quem vai atrasar, e a maioria dos sinalizados chega no prazo.
- **Mudança no tempo:** a taxa de atraso varia de ~1% a ~19% por mês. O teste tem 4,4% de
  atrasos contra 8,0% no treino, por isso a precisão real depende do mês. É preciso **monitorar e retreinar**.
- **O desempenho varia muito entre os meses do teste.** O lift de 1,9 é do período inteiro. Mês a mês
  (`reports/desempenho_mensal_teste.csv`):

| Mês | Pedidos | Taxa de atraso | Lift da PR-AUC | % na faixa alta | Prazo prometido mediano (dias) |
|---|---|---|---|---|---|
| 2018-04 | 6798 | 4,5% | 4,06 | 14,9% | 23,4 |
| 2018-05 | 6749 | 6,6% | 2,40 | 16,3% | 21,5 |
| 2018-06 | 6096 | 1,2% | 6,60 | 7,8% | 27,3 |
| 2018-07 | 6156 | 3,4% | 1,51 | 29,4% | 19,3 |
| 2018-08 | 6351 | 6,2% | 0,95 | 28,3% | 13,4 |

  O pior mês é 2018-08, com lift 0,95 (1,0 = acaso): nele o modelo **não ordenou** o risco melhor que o acaso.
  O prazo prometido mediano também mudou bastante entre os meses, e o prazo é o atributo mais importante do modelo
  (seção 8). É uma hipótese coerente para a variação, não uma causa comprovada.
- **A faixa alta passou dos 10% planejados:** foram 19,3% no teste. O corte é um **valor fixo de escore**
  escolhido na validação; quando a distribuição dos escores muda, a parcela de pedidos acima dele também muda. Em uso real,
  o corte deve ser recalculado periodicamente pelo percentil 90 dos escores recentes. Não ajustamos com o teste para não contaminá-lo.
- **Desempenho por região do cliente** (teste, no limiar):

| Região | Pedidos | Taxa real | Recall | Taxa de falso positivo |
|---|---|---|---|---|
| Nordeste | 2793 | 9,9% | 93,8% | 82,0% |
| Norte | 505 | 7,5% | 84,2% | 63,6% |
| Centro-Oeste | 1837 | 4,1% | 94,7% | 70,5% |
| Sudeste | 22707 | 4,1% | 70,5% | 43,0% |
| Sul | 4308 | 2,6% | 64,0% | 58,7% |

  A região tem forte efeito logístico, e o modelo sinaliza mais as regiões distantes. Para o **atendimento**,
  isso significa mais contatos desnecessários no Norte e Nordeste. Para a **logística**, é um sinal legítimo de
  rota longa. Não é uso discriminatório porque não afeta preço nem acesso, mas deve ser monitorado
  (`reports/analise_erros.csv`).
- **Falsos negativos** são, em mediana, pedidos **na mesma UF e com prazo prometido curto** (perfil "entrega local
  rápida"), que atrasam por eventos posteriores à compra. Para o atendimento, esses clientes reclamam sem aviso prévio,
  então o processo reativo continua necessário (`reports/perfil_erros_mediana.csv`).
- **Muitos sinalizados:** o limiar de máximo F2 sinaliza cerca de metade dos pedidos do teste (51,4%). É o
  preço de encontrar 76,1% dos atrasos com um sinal fraco. Por isso a faixa **média** pede só acompanhamento
  (barato), e o contato proativo fica para a **alta**. Se a operação não comportar esse volume, o limiar pode subir: a
  curva em `reports/limiar_curva.csv` mostra a troca entre recall e volume.
- **Escala do escore de risco (ordenação):** ver a nota da seção 6.
- **População:** treinado só com pedidos entregues. Pedidos que serão cancelados também recebem escore.

## 10. Versão e manutenção
- Retreinar quando: a taxa de atraso real se afastar da faixa histórica, o lift mensal da PR-AUC cair abaixo de
  1,4 (o pior bloco da validação temporal teve 1,52), ou mudar a política de prazos. Esse mínimo é um critério de
  operação, definido depois da análise do teste: não mudou o modelo, o limiar nem as faixas.
- Por esse critério, o alerta teria disparado no teste em: **2018-08**. Antes de um uso real, o modelo
  precisaria ser retreinado com dados mais recentes.
- Toda predição grava `versao_modelo`. A linhagem dos dados está em `reports/linhagem_dados.json`.
- Bibliotecas: {'python': '3.12.10', 'scikit-learn': '1.9.1', 'pandas': '3.1.1', 'numpy': '2.5.5', 'joblib': '1.6.0'}.
