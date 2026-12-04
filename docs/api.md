# API do back-end (Spring Boot)

> Documentação interativa: **http://localhost:8080/swagger-ui.html** (clique em *Authorize* e cole o token).
> Este arquivo resume as decisões de projeto da API.

## Arquitetura em camadas

```
controller  -> recebe HTTP, valida (@Valid), chama o serviço, devolve DTO + status
service     -> regras de negócio (dono do registro, revisão, histórico imutável, auditoria)
repository  -> Spring Data JPA (consultas; Specifications para filtros)
entity      -> tabelas (JPA); enums do domínio
dto         -> records de entrada/saída (nunca expomos entidade)
mapper      -> conversão entidade <-> DTO, escrita à mão
exception   -> ApiException (404/409/422/401/503) + GlobalExceptionHandler (formato padrão)
security    -> JwtService, JwtAuthFilter, RateLimitFilter, respostas 401/403/429
config      -> SecurityConfig, OpenApiConfig, AppProperties, DataSeeder
```

## Modelo de dados (Flyway `V1__schema_inicial.sql`)

```
usuario 1 ──< registro_analise 1 ──< predicao 1 ──< solicitacao_revisao
   │  (responsável)                    │ (quem executou)        │ (solicitante, revisor)
   └───────────────────────────────────┴────────────────────────┘
log_auditoria (append-only)     refresh_token (hash SHA-256)
```

| Tabela | Papel | Destaques |
|---|---|---|
| `usuario` | operador ou gestor | e-mail único (409 se repetir); `senha_hash` BCrypt; `ativo` |
| `registro_analise` | os dados do pedido (13 campos do modelo) | FK para o responsável; `CHECK`s com as regras de qualidade; `excluido_em` (soft delete) |
| `predicao` | **histórico imutável** | nova linha a cada execução; guarda escore de risco, classe, faixa, mensagem, fatores (JSON), **a entrada exata enviada ao modelo** (JSON), versão do modelo e data/hora |
| `solicitacao_revisao` | revisão humana (LGPD art. 20) | status PENDENTE → EM_ANALISE → CONCLUIDA; prazo de 15 dias; revisor ≠ solicitante e ≠ autor da análise |
| `log_auditoria` | quem fez o quê | append-only; e-mail mascarado |
| `refresh_token` | renovação de sessão | só o hash; rotação a cada uso |

**Imutabilidade em três níveis:** (1) não existe endpoint `PUT`/`DELETE` de predição; (2) a entidade é `@Immutable`
e as colunas são `updatable=false`; (3) no PostgreSQL, o trigger `bloquear_alteracao` (`db/postgres/V2`) recusa
`UPDATE` e `DELETE` em `predicao` e `log_auditoria`.

## Chamada ao model-service

O model-service é chamado pelo back-end (`ModeloClient`) por HTTP na rede interna, com um **token compartilhado**:
se `MODEL_SERVICE_TOKEN` estiver definido, o back-end envia o valor no cabeçalho `X-Service-Token`, e o model-service
responde **401** a chamadas sem o token ou com token diferente (exceto `GET /health`). Com a variável vazia, essa
checagem fica desligada, e a proteção é só o isolamento de rede.

## Autenticação (JWT + BCrypt)

1. `POST /api/auth/login {email, senha}` → o serviço busca o usuário e confere a senha com `BCrypt.matches`.
2. Se der certo, devolve `accessToken` (JWT HS256, 30 min) e `refreshToken` (aleatório, 7 dias; no banco fica só o SHA-256).
3. Toda chamada protegida envia `Authorization: Bearer <accessToken>`. O `JwtAuthFilter` valida assinatura, emissor e
   expiração, carrega o usuário **do banco** (se foi desativado, o token deixa de valer) e define o papel `ROLE_OPERADOR`
   ou `ROLE_GESTOR`.
4. Quando o access token expira: `POST /api/auth/refresh {refreshToken}` → par novo; o refresh antigo é revogado.

**Por que BCrypt:** é lento de propósito e usa um salt aleatório por senha. Num vazamento, testar senhas fica caro, e
senhas iguais geram hashes diferentes. **Por que JWT:** a API é stateless (não guarda sessão), e a assinatura impede
que alguém troque OPERADOR por GESTOR no token.

## Autorização

| Regra | Onde é aplicada |
|---|---|
| Rotas públicas: login, refresh, Swagger, health, `/api/publico/**` | `SecurityConfig` |
| `/api/auditoria`, `/api/dashboard`, `/api/exportacao`, `/api/usuarios` só GESTOR | `SecurityConfig` **e** `@PreAuthorize` no `GestaoController` |
| Decidir revisão só GESTOR | `@PreAuthorize("hasRole('GESTOR')")` |
| OPERADOR só vê os próprios registros e predições | serviços (`carregarVisivel`, filtros nas consultas). Registro alheio → **404** (não revelamos que existe) |
| Revisor ≠ solicitante e ≠ quem fez a análise ou executou a predição | `RevisaoService` → **422** |

## Endpoints

| Método | Rota | Perfil | Sucesso | Erros |
|---|---|---|---|---|
| POST | `/api/auth/login` | público | 200 | 400, 401, 429 |
| POST | `/api/auth/refresh` | público | 200 | 400, 401 |
| POST | `/api/auth/logout` | logado | 204 | 401 |
| GET | `/api/auth/me` | logado | 200 | 401 |
| POST | `/api/analises` | logado | **201** + Location | 400, 401, 422, 503 |
| GET | `/api/analises?inicio&fim&usuarioId&codigoPedido&page&size&sort` | logado | 200 | 400, 401 |
| GET | `/api/analises/{id}` (com histórico) | dono ou gestor | 200 | 401, 404 |
| PUT | `/api/analises/{id}` (gera nova predição) | dono ou gestor | 200 | 400, 401, 404, 422, 503 |
| DELETE | `/api/analises/{id}` (soft delete) | dono ou gestor | **204** | 401, 404 |
| GET | `/api/analises/{id}/predicoes` | dono ou gestor | 200 | 404 |
| POST | `/api/analises/{id}/predicoes` (reexecutar) | dono ou gestor | 201 | 404, 503 |
| GET | `/api/analises/{id}/responsavel` | dono ou gestor | 200 | 404 |
| GET | `/api/predicoes?inicio&fim&usuarioId&faixa&comRevisao` | logado (operador: só as suas) | 200 | 400 |
| GET | `/api/predicoes/{id}` | dono ou gestor | 200 | 404 |
| POST | `/api/predicoes/{id}/revisoes` | dono ou gestor | **201** | 400, 404, **409** |
| GET | `/api/revisoes?status` | logado (operador: as que pediu) | 200 | |
| GET | `/api/revisoes/{id}` | solicitante ou gestor | 200 | 404 |
| PATCH | `/api/revisoes/{id}` | **GESTOR** | 200 | 400, **403**, 404, 409, 422 |
| GET | `/api/auditoria?inicio&fim&usuarioId&acao` | **GESTOR** | 200 | 403 |
| GET | `/api/dashboard?inicio&fim` | **GESTOR** | 200 | 403 |
| GET | `/api/exportacao/predicoes.csv?inicio&fim` | **GESTOR** | 200 (CSV) | 403 |
| GET/POST | `/api/usuarios` | **GESTOR** | 200 / 201 | 403, 409 |
| GET/PUT/DELETE | `/api/usuarios/{id}` | **GESTOR** | 200 / 200 / 204 | 403, 404, 422 |
| GET | `/api/usuarios/{id}/predicoes` | **GESTOR** | 200 | 403, 404 |
| GET | `/api/modelo/schema`, `/api/modelo/info` | logado | 200 | 503 |
| GET | `/api/publico/modelo` | público | 200 | 503 |

**Códigos usados:**
- **200** OK
- **201** criado
- **204** sem conteúdo
- **400** entrada inválida (Bean Validation, JSON malformado, enum fora do domínio, campo desconhecido)
- **401** sem token ou credencial errada
- **403** papel insuficiente
- **404** não existe ou não é visível
- **406** formato pedido no `Accept` não disponível
- **409** conflito (e-mail repetido, revisão já em aberto ou concluída)
- **415** `Content-Type` que não é JSON
- **422** regra de negócio (categoria fora do catálogo, revisor = solicitante ou autor da análise, desativar a si mesmo)
- **429** rate limit
- **503** modelo indisponível

## Formato de erro (padrão em toda a API)

```json
{
  "timestamp": "2026-11-26T04:20:00Z",
  "status": 400,
  "erro": "Bad Request",
  "mensagem": "Dados inválidos",
  "caminho": "/api/analises",
  "campos": [
    {"campo": "parcelas", "mensagem": "parcelamento (mais de 1 parcela) só é permitido no cartão de crédito (CON-04)"},
    {"campo": "ufCliente", "mensagem": "valor 'XX' inválido ou em formato incorreto"}
  ]
}
```

Stack trace e mensagens internas **nunca** saem na resposta (DLP); o detalhe fica só no log do servidor.

## Validação = regras de qualidade da governança

O `AnaliseRequest` aplica com Bean Validation as mesmas regras de `ml/quality_rules.py` (tabela lado a lado em
`docs/governanca.md` §7.1). Cada anotação tem o ID da regra num comentário, e as mensagens das regras cruzadas citam o ID
(ex.: "(CON-04)"). A ACU-09 (categoria no catálogo) depende da lista do modelo e é conferida no serviço (**422**). O banco
repete as principais regras como `CHECK` (terceira barreira), e o model-service valida de novo pelo `input_schema.json`.

## Extras implementados

| Extra | Como |
|---|---|
| 11 Paginação e filtros | `page`, `size`, `sort` + filtros por período, usuário, faixa e "com revisão" (Specifications JPA) |
| 17 Testes | 29 testes: integração MockMvc+H2 (sucesso, 400, 401, 403, 404, 406, 409, 415, 422, 503, histórico, soft delete, revisão, CSV, Swagger) e unitários (DTO e `RevisaoService` com Mockito) |
| 14 Soft delete | `registro_analise.excluido_em`; usuários são desativados, nunca apagados |
| 13 Auditoria | `log_auditoria`: login (ok/falha), criar/atualizar/excluir análise, predição, revisão, exportação, gestão de usuários e acessos negados |
| 15 Dashboard | total, por faixa, %, por usuário, evolução diária, revisões em aberto/atrasadas |
| 12 Refresh token | rotativo, guardado como hash, revogado em logout, troca de senha e desativação |
| 20 Gestão de usuários | CRUD de usuários para o gestor (com proteção contra desativar a si mesmo) |
| 16 Exportação CSV | mascarada: região, mês/ano, faixa de valor, e-mail mascarado, sem IDs nem categoria |
| 18 Rate limiting | 10 logins/min por IP (atrás do nginx, o IP vem do `X-Forwarded-For`, que o nginx sobrescreve); 60 escritas/min por usuário → 429 |
| 19 Cache | Caffeine, 10 min, **só** `model-info` e `input-schema` (mudam apenas em novo deploy do modelo). Predições nunca são cacheadas: cada uma é um registro novo e pessoal |
