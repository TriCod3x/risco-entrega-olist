# Roteiro do vídeo (até 10 minutos)

**Preparação:**
- Supabase **reativado** (o plano gratuito pausa depois de ~7 dias).
- Sistema no ar (`docker compose up` ou os 3 terminais do README §7.5).
- Uma aba no front-end, uma no Swagger e uma no `docs/model_card.md`.
- Usuários de teste do `.env.example`.

Cada integrante apresenta uma parte (todos aparecem e falam).

| Tempo | Quem | Tela | O que dizer e mostrar |
|---|---|---|---|
| 0:00–0:45 | Italo | README (topo) | Problema: prever, **na compra**, se o pedido vai atrasar além da data prometida. Usuários: atendimento/logística e gestor. Base Olist (CC BY-NC-SA 4.0), ~100 mil pedidos. Sistema de **apoio à decisão**. |
| 0:45–2:00 | Italo | `notebooks/02` (gráficos) + `docs/governanca.md` | Junção no nível pedido e as armadilhas (avaliações duplicadas, geolocation com até 746 lat/long por CEP). Qualidade antes e depois. **k-anonimato**: CEP + data/hora → 99,45% únicos; depois do tratamento, 0,18%. CEP → UF, HMAC com salt, comentário removido. Supabase em São Paulo, TLS. |
| 2:00–3:45 | Frazão | `notebooks/03` (vazamento, comparação, limiar) | **Vazamento**: a data de entrega tem AUC 1,0 e saiu; o `shipping_limit_date` saiu mesmo com AUC 0,5 ("eu teria isso na hora?"). **Divisão temporal**. Métrica PR-AUC + F2 (falso negativo custa mais). **A história do mês**: parecia ótimo no CV embaralhado e não generalizava; a validação temporal corrigiu. Resultado honesto: ~2× o Dummy; a faixa alta tem quase o dobro de atrasos da média. |
| 3:45–4:30 | João | `notebooks/04` (SHAP) | Permutation importance (prazo e UF dominam). SHAP local. A explicação da API coincide com o SHAP em 93% dos casos. |
| 4:30–7:00 | João | Front-end | **Login como operador** → Nova análise (selects vindos do modelo; mostrar um erro de validação: parcelas no boleto) → enviar → **resultado**: "Alto risco de atraso…", 3 fatores, aviso de apoio à decisão → **Solicitar revisão humana** → Minhas análises. Abrir "Sobre o modelo" e "Privacidade" (páginas públicas). |
| 7:00–8:45 | Nicolas | Front-end (gestor) + Swagger | **Login como gestor** → Revisões: decidir a revisão (alterar a faixa com justificativa) → **Auditoria**: filtros por período, usuário e faixa, a coluna de revisão, o log de acessos (login falho, acesso negado) e a **exportação CSV mascarada** → Dashboard. No Swagger: cadeado, `POST /api/auth/login`, e um **403** com o token de operador em `/api/auditoria`. |
| 8:45–9:40 | Nicolas | Código (rápido) | Camadas do Spring; histórico **imutável** em 3 níveis (sem endpoint, `@Immutable`, trigger no Postgres); operador vê registro de outro → 404; `./mvnw test`: 29 testes passando. |
| 9:40–10:00 | Italo | README §5 e §9 | Limitações (sinal fraco na compra, escore não calibrado, monitorar e retreinar) e a declaração de uso de IA generativa. Encerramento. |

**Dicas:**
- Ensaie o fluxo antes, com dados já cadastrados: um pedido de rota longa (SP → AL, boleto, prazo curto) e um local
  (SP → SP, prazo longo) mostram bem o contraste entre as faixas.
- Grave em 1080p, com a fonte do navegador em 110–125%.
- Não mostre o `.env` nem o painel do Supabase com a senha aparente.
