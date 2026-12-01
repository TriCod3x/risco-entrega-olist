# Guia para a entrevista técnica

> Qualquer integrante pode ser perguntado sobre qualquer parte. Leia tudo, não só a sua área.
> As respostas são curtas de propósito: diga a resposta e depois dê **um** número ou exemplo do nosso sistema.
> Onde aprofundar: entre colchetes, o arquivo de referência.

## Visão geral (todos)

**1. Qual problema o sistema resolve?**
Na hora da compra, estimar se o pedido vai chegar **depois da data prometida**, para a logística priorizar o envio e o
atendimento avisar o cliente antes da reclamação. É a variante B do contexto 5. [README §1]

**2. Por que variante B e não A (nota baixa)?**
O alvo de B vem de duas datas objetivas (entrega × prometida), sem os problemas das avaliações: pedidos com várias
avaliações, `review_id` repetido, pedidos sem avaliação. E a principal causa de nota baixa é justamente o atraso, que só
se conhece depois. [notebook 01]

**3. Desenhe a arquitetura.**
Navegador (React) → back-end Spring (JWT, regras, histórico) → model-service FastAPI (modelo `.joblib`) e Postgres no
Supabase (só como banco, via JDBC + Flyway). O front-end nunca fala com o modelo nem com o banco. [README §3]

**4. Por que um microserviço Python para o modelo?**
O Java não lê o `.joblib` do scikit-learn. O serviço carrega o Pipeline inteiro e expõe `/predict`; o back-end chama por
HTTP na rede interna, com um token de serviço. [model-service/README.md]

## Inteligência Artificial

**5. Qual é o alvo exatamente?**
`atrasado = 1` se a **data** de entrega é posterior à **data** prometida. A data prometida não tem horário; comparar o
horário marcaria como atrasado quem recebeu no próprio dia (8,11% contra 6,77%). [prepare_data.py, passo 10]

**6. Qual erro custa mais e qual métrica vocês usaram?**
O falso negativo (atrasou e ninguém agiu) custa mais que o falso positivo (uma conferência à toa). Por isso a métrica
**principal é PR-AUC**, que avalia a ordenação e foca na classe rara (~7%), e a **operacional é F2**, em que o recall pesa
4× a precisão. A acurácia engana: o Dummy acerta 95,6% no teste dizendo sempre "no prazo". [model_card §4]

**7. O que é vazamento e quais colunas vocês removeram?**
Vazamento é usar no treino uma informação que não existe na hora da decisão. Removemos:
- a data real de entrega (AUC 1,0: é o próprio alvo);
- o tempo real de entrega (AUC 0,97);
- os dias até o envio à transportadora;
- `shipping_limit_date`;
- `order_approved_at`;
- tudo de avaliações (a nota tem AUC 0,83, porque é consequência do atraso);
- o status final.

A tabela com o motivo de cada uma está em `reports/vazamento.csv`. [notebook 03 §2]

**8. O `shipping_limit_date` tem AUC 0,5. Por que tirar se ele "não ajuda"?**
Vazamento não é sobre a coluna ser forte; é sobre ela **existir na hora da decisão**. Ela é calculada como *aprovação + N
dias*, e a aprovação vem depois da compra. A pergunta certa é "eu teria isso na hora?", não "isso ajuda?".

**9. E o `order_approved_at`?**
Discutimos. A aprovação chega minutos depois (cartão) ou dias depois (boleto). Escolhemos decidir **na compra**, para dar
mais antecedência à logística. O efeito do boleto entra pela feature `tipo_pagamento`.

**10. Por que divisão temporal?**
O modelo vai prever pedidos futuros, e a taxa de atraso muda muito por mês (de ~1% a ~19%). Treino: jan/2017 a mar/2018.
Teste: abr a ago/2018, separado antes de qualquer escolha. Uma divisão aleatória deixaria o modelo "ver" o mesmo mês no
treino e no teste. [notebook 01 §3]

**11. Vocês usaram StratifiedKFold?**
Sim, na comparação de modelos (pedido pela disciplina): ele mantém ~8% de positivos em cada dobra. Mas ele se mostrou
otimista, porque mistura meses. Por isso o **critério de escolha** é uma validação temporal dentro do treino: treina até
set/2017 e valida out–dez; treina até dez/2017 e valida jan–mar. [model_card §5]

**12. Conte a história do "mês da compra".**
A 1ª versão usava mês e dia da semana. Na validação embaralhada parecia ótima (PR-AUC 0,28), mas no teste deu 0,087.
Sem usar o teste para escolher nada, rodamos uma validação temporal no treino. Com o mês, o lift era 3,49 na validação
embaralhada e só 1,46 na temporal; sem mês e dia, 1,70 na temporal. O mês fazia o modelo **decorar** meses específicos.
Removemos o mês e passamos a escolher pela validação temporal. O teste ficou praticamente igual (0,084), mas agora a
validação **prevê** o teste de forma honesta. [model_card §5.1]

**13. Como é o Pipeline?**
`DerivarFeatures` (prazo, distância entre UFs, mesma UF, região, frete/valor) → `ColumnTransformer`, que faz:
- nas numéricas: imputação pela mediana + `StandardScaler`;
- nas categóricas: imputação pela moda + `OneHotEncoder(handle_unknown="ignore")`.

Depois vem o classificador. Tudo num objeto só, salvo com joblib: a API recebe o pedido no formato original. [train.py]

**14. Por que padronizar se o modelo final é de árvore?**
Para comparar todos os modelos com o mesmo pré-processamento: Regressão Logística e SVM precisam de escala. Para
árvores, a padronização é inofensiva.

**15. Por que `handle_unknown="ignore"`?**
Se chegar uma categoria nunca vista, ela vira um vetor de zeros em vez de derrubar a predição. Na prática, a API ainda
valida a categoria contra o catálogo (ACU-09).

**16. Quais modelos vocês compararam e qual ganhou?**
Dummy, Regressão Logística, SVM linear, Árvore de Decisão, Random Forest e Gradient Boosting (com e sem balanceamento).
Na validação temporal, o Gradient Boosting balanceado teve lift 1,75 contra 1,72 da Logística e 1,70 do Random Forest.
Ficam próximos: o limite está na informação disponível na compra, não no algoritmo. [comparacao_modelos.csv]

**17. Como trataram o desbalanceamento?**
Com duas técnicas:
1. `class_weight="balanced"`: cada atraso pesa ~12× na perda.
2. Ajuste do limiar pelo custo.

Sem balancear, o recall no limiar de 0,5 é praticamente zero. Não usamos SMOTE nem undersampling: o undersampling joga
fora dados, e o SMOTE inventa pedidos com combinações de UF e categoria que não fazem sentido.

**18. Por que o limiar é 0,445 e não 0,5?**
É o ponto de **máximo F2** nas predições da validação temporal (meses não vistos), escolhido sem usar o teste. Ali o
modelo encontra ~70% dos atrasos sinalizando ~48% dos pedidos. [notebook 03 §8]

**19. Como definiram as faixas?**
- **Baixo:** abaixo do limiar.
- **Alto:** os 10% de maior risco. É um critério de **capacidade**: o contato proativo é caro, e 1 em cada 10 pedidos é
  o que o atendimento consegue contatar.
- **Médio:** o que fica entre os dois, e pede uma ação barata (acompanhar a postagem).

Testamos antes um critério de precisão = 2× a taxa base, mas a faixa média ficava vazia.

**E por que a faixa alta deu 19,3% no teste, e não 10%?** O corte (0,644) é um escore fixo, escolhido na validação. Nos meses
do teste a distribuição dos escores mudou (em julho e agosto, ~29% dos pedidos passaram do corte). Em uso real, o corte seria
recalculado pelo percentil 90 dos escores recentes. Não ajustamos com o teste para não contaminá-lo. [model_card §9]

**20. Qual o desempenho real?**
No teste:
- PR-AUC 0,084, contra 0,044 do Dummy (~2×); ROC-AUC 0,68.
- Recall 76%, sinalizando 51% dos pedidos.
- A faixa baixa atrasou 2,2%, a alta 8,3%, e a média do período foi 4,4%.

É modesto e foi apresentado assim: o modelo ordena o risco, mas não adivinha cada pedido. [model_card §7]

**O desempenho é estável?** Não. O lift mensal no teste vai de 6,6 (jun/2018) a 0,95 (ago/2018), quando ele não ordenou melhor
que o acaso. O prazo prometido mediano caiu de 27 para 13 dias nesse intervalo, e o prazo é o atributo mais importante: é uma
hipótese, não uma causa provada. Pelo nosso critério (lift mensal < 1,4), agosto dispararia o retreino. [model_card §9 e §10]

**21. A "probabilidade" é uma probabilidade?**
Não exatamente. O `class_weight` infla a escala: na validação, a média prevista foi 44,7% contra 11% de atrasos reais.
Por isso a interface mostra a **faixa** e chama o número de "escore de risco".

**22. Como explicam uma predição?**
- **Global:** permutation importance. O prazo prometido e a UF do cliente dominam.
- **Local, na API:** troca cada grupo de features pelo valor típico do treino e mede quanto o escore muda. Devolve os 3
  maiores impactos em frases como "cliente em AL (Nordeste) (+)".
- **No notebook:** SHAP. O fator nº 1 da API está entre os 3 do SHAP em 93% dos casos. [notebook 04]

**23. Por que a API não usa SHAP direto?**
O SHAP é uma dependência pesada e específica para árvores. O método por substituição funciona com qualquer modelo, custa
uma predição em lote e foi validado contra o SHAP.

**24. Onde o modelo mais erra e o que isso causa?**
- **Falsos negativos:** pedidos na mesma UF e com prazo curto, que atrasam por eventos posteriores. O cliente reclama sem
  aviso, então o atendimento reativo continua necessário.
- **Falsos positivos:** concentrados em rotas longas (Nordeste: 82% de falso positivo). Geram avisos desnecessários, por
  isso o contato proativo fica só para a faixa alta.

[analise_erros.csv]

**25. Houve busca de hiperparâmetros?**
Sim: RandomizedSearchCV com 20 combinações nas dobras temporais (taxa de aprendizado, folhas, iterações, regularização,
fração de features). A PR-AUC passou de 0,194 para 0,199. O ganho é pequeno, o que confirma que o limite está nos dados.

## Governança de dados e LGPD

**26. Como fizeram a junção das tabelas?**
No nível pedido, agregando antes de juntar:
- **itens:** quantidade, somas de preço e frete, peso, volume, número de vendedores, categoria do item mais caro;
- **pagamentos:** tipo com maior valor, parcelas.

Juntar sem agregar multiplicaria linhas. [prepare_data.py]

**27. Quais armadilhas do Olist vocês trataram?**
- 547 pedidos com várias avaliações e 1.603 linhas com `review_id` repetido: a tabela de avaliações saiu inteira.
- 768 pedidos sem avaliação.
- Status canceled/unavailable/em andamento: fora da população, porque não têm desfecho.
- 166 envios antes da compra: mantidos e sinalizados.
- 2 categorias sem tradução: traduzidas à mão.
- Geolocation com até 746 pares lat/long por prefixo de CEP: usamos só a mediana por UF.

[armadilhas_olist.csv]

**28. Como classificaram os dados?**
Em duas dimensões:
- **LGPD:** pessoal, pessoal sensível ou não pessoal;
- **Confidencialidade:** público, interno, confidencial ou restrito.

Das 85 colunas, 55 são não pessoais, 29 pessoais e 1 sensível (o comentário livre, que pode conter dado de saúde).
Atenção: um dado "não pessoal" vira pessoal quando ligado a um cliente identificável. [catalogo_dados.md]

**29. O que são quase-identificadores? Quais vocês tinham?**
São atributos que, combinados, identificam alguém. Tínhamos: CEP + cidade + UF, lat/long, data e hora da compra,
`customer_unique_id`, vendedor (pode ser pessoa física) e o comentário. CEP + data/hora deixava **99,45%** dos pedidos
únicos (k-anonimato). [notebook 02 §5]

**30. Por que o CEP foi generalizado?**
O prefixo do CEP + o dia da compra localiza a pessoa: 95% dos pedidos ficavam únicos. A UF basta para a logística e,
sozinha, não identifica ninguém (k mínimo = 40). A distância entre UFs aproveita a geografia sem guardar a localização.

**31. O que é pseudonimização e como fizeram?**
É trocar o identificador por um código que só quem tem um segredo consegue ligar de volta. Usamos HMAC-SHA256 com um salt
no `.env`. Um SHA-256 sem salt não serviria: os IDs do Olist são públicos, então bastaria calcular o hash de todos. Pela
LGPD, o dado pseudonimizado **continua sendo pessoal** (só o anonimizado sai da lei, art. 12).

**32. Que princípios da LGPD vocês aplicaram?**
- **Finalidade:** só prever atraso.
- **Necessidade:** 13 campos; CEP, cidade e comentário removidos.
- **Segurança:** TLS, BCrypt, HMAC, controle de acesso, logs.
- **Transparência:** página do modelo e aviso de privacidade.
- **Não discriminação:** a região é tratada como fator logístico e o efeito é monitorado.

**33. Dê exemplos de regras de qualidade, por dimensão.**
- **Acurácia:** preço > 0; parcelas de 1 a 24; UF válida.
- **Completude:** campos obrigatórios.
- **Consistência:** data prometida > compra; parcelamento só no crédito; vendedores ≤ itens.
- **Tempestividade:** compra não pode estar no futuro; janela de dados confiáveis.

São 36 regras. As 18 que valem para um pedido estão também na API Java e no model-service. [governanca.md §7]

**34. Quem é o controlador, o operador e o encarregado?**
- **Controlador:** o marketplace, que decide finalidade e meios.
- **Operador:** o Supabase, que hospeda o banco por ordem do controlador.
- **Encarregado (DPO):** canal com os titulares e com a ANPD; no projeto, o Italo.

Data Owner, Steward e Custodian são papéis internos de governança. [governanca.md §8]

**35. O que diz o art. 20 da LGPD e como o sistema atende?**
O titular pode pedir **revisão de decisão tomada só por meios automatizados** e receber informação sobre os critérios.
No sistema:
- o botão "Solicitar revisão humana" registra o pedido;
- um gestor **diferente** de quem pediu decide em até 15 dias;
- a predição original não muda, e a decisão fica registrada e é guardada por 5 anos.

**36. Onde ficam os dados e como estão protegidos?**
No Supabase, região São Paulo (sem transferência internacional), com TLS (`sslmode=require`) e criptografia em repouso.
As credenciais ficam só no `.env`, e o repositório tem apenas o `.env.example`. A exportação é mascarada: região, mês e
faixa de valor, o que deixa 0,01% de registros únicos.

## Back-end

**37. Como funciona o JWT?**
É um token assinado (HS256) com o id, o e-mail, o papel e a expiração (30 min). O servidor assina com um segredo que só
ele conhece; quem trocar OPERADOR por GESTOR quebra a assinatura. A API não guarda sessão (stateless). Para renovar, há um
refresh token rotativo, guardado só como hash. [JwtService.java]

**38. Por que BCrypt?**
Porque é lento de propósito (custo 10) e usa um salt aleatório por senha. Num vazamento, testar senhas fica caro, e senhas
iguais geram hashes diferentes. O MD5 e o SHA-256 puro são rápidos demais para senha.

**39. Como o operador é impedido de ver dados de outro?**
No **servidor**, não só na tela. Os serviços filtram pelo dono (`carregarVisivel` e os filtros nas consultas). Se o
operador pede o registro de outro, recebe **404**, não 403, para não revelar que o registro existe. Rotas de gestor têm
proteção dupla: `SecurityFilterChain` + `@PreAuthorize`. Há teste automatizado para isso.

**40. Como garantem que o histórico de predições é imutável?**
Em três níveis:
1. Não existe endpoint de alterar ou apagar predição.
2. A entidade é `@Immutable`, com colunas `updatable=false`.
3. No Postgres, um trigger recusa UPDATE e DELETE.

Editar um registro gera uma **nova** predição, e cada predição guarda a entrada exata com que foi feita.

**41. Quais status HTTP vocês usam e quando?**
- **201:** criar.
- **204:** excluir.
- **400:** validação ou JSON inválido.
- **401:** sem token.
- **403:** sem papel.
- **404:** não existe ou não é seu.
- **409:** e-mail repetido ou revisão já em aberto.
- **422:** regra de negócio (categoria fora do catálogo, revisor = solicitante ou autor da análise).
- **429:** rate limit.
- **503:** modelo fora do ar.

O formato de erro é sempre o mesmo. [docs/api.md]

**42. Qual a diferença entre 400 e 422 aqui?**
- **400:** a requisição está malformada ou viola uma regra de campo (Bean Validation), por exemplo UF "XX" ou parcelas
  no boleto.
- **422:** a requisição está bem formada, mas fere uma regra que depende de estado ou de outra fonte, por exemplo uma
  categoria que não existe no catálogo do modelo, ou um gestor revisando o próprio pedido.

**43. Por que Flyway e não `ddl-auto=update`?**
As migrações são versionadas, revisáveis e reproduzíveis em qualquer banco (Supabase, local, H2). O Hibernate só
**valida** o esquema. Criar tabelas pelo painel do Supabase seria invisível no Git.

**44. Por que não usaram Supabase Auth/RLS?**
Autenticação, autorização e regras de negócio são critérios avaliados no back-end, e ficam auditáveis no Spring. O
Supabase é só o PostgreSQL hospedado.

**45. Como testaram?**
29 testes no back-end:
- integração com MockMvc + H2: sucesso, 400, 401, 403, 404, 406, 409, 415, 422, 503, histórico, soft delete, revisão e exportação;
- unitários com Mockito.

O model-service é simulado; nenhum teste usa o Supabase. O model-service tem mais 24 testes em pytest.
Testes em H2 não substituem a subida contra o PostgreSQL real; ver pergunta 48.

**46. O que fica em cache e por quê?**
Só os metadados e o schema do modelo (Caffeine, 10 min), que mudam apenas quando um modelo novo é implantado. As
predições nunca vão para o cache: cada execução precisa gerar uma linha nova no histórico.

**47. O que acontece se o model-service cair?**
O back-end devolve **503** e nada é salvo: a criação do registro e a predição estão na mesma transação.

**48. Os testes rodam em H2. Como garantem que funciona no PostgreSQL de verdade?**
Os testes de integração usam H2 por serem rápidos e independentes de rede, mas H2 é mais permissivo. Ao subir o sistema contra o Supabase (PostgreSQL 17), o `ddl-auto=validate` do Hibernate recusou o schema: as colunas `uf_cliente` e `uf_vendedor` são `CHAR(2)` na migration e a entidade esperava `VARCHAR`. Corrigimos na entidade `RegistroAnalise` com `@JdbcTypeCode(SqlTypes.CHAR)`, sem alterar a migration já aplicada (mudar quebraria o checksum do Flyway). Lição: Flyway versionado + validação de schema pegam divergências que o H2 esconde. Por isso a subida real contra o Postgres faz parte da verificação antes da entrega.
