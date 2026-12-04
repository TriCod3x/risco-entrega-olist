# Risco de Entrega: apoio à decisão para pedidos com risco de atraso

Projeto integrado de Inteligência Artificial, Governança de Dados e Desenvolvimento Back-end.
UNIFSA, Engenharia de Software, 2026. **Contexto 5, variante B**: *o pedido vai ser entregue depois da data prevista?*

| | |
|---|---|
| **Autores** | Italo · Frazão · Nicolas · João |
| **Professores** | Anderson (Desenvolvimento Back-end) · Heloisa (Inteligência Artificial e Governança de Dados) |
| **Entrega** | 03/12/2026 |

---

## 1. Problema e usuários

Um marketplace quer identificar, **no momento da compra**, os pedidos com maior risco de serem entregues **depois da data
prometida ao cliente**, para agir antes que o cliente reclame ou avalie mal.

| Usuário | Perfil no sistema | O que faz |
|---|---|---|
| Atendimento e logística | `OPERADOR` | registra o pedido, recebe a faixa de risco (baixo / médio / alto), prioriza o envio ou avisa o cliente, pede revisão humana |
| Gestor / auditor | `GESTOR` | vê o histórico geral e a auditoria, decide revisões, acompanha indicadores, exporta dados mascarados, gerencia usuários |

O sistema é **apoio à decisão**: ele não bloqueia compras, não muda preços e não decide sozinho. Toda predição pode ser
revista por uma pessoa (LGPD, art. 20).

## 2. Dados e fonte

**Brazilian E-Commerce Public Dataset by Olist**: cerca de 100 mil pedidos de 2016 a 2018, em 9 tabelas (pedidos, itens,
pagamentos, avaliações, clientes, vendedores, produtos, geolocalização e tradução de categorias).

> Olist; Sionek, A. *Brazilian E-Commerce Public Dataset by Olist*. Kaggle, 2018.
> <https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce>, DOI 10.34740/KAGGLE/DSV/195341.
> Licença **[CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)**: atribuição, uso não comercial, compartilhamento pela mesma licença.

**Uso dos dados.** Os dados foram usados exclusivamente para os fins deste trabalho. Não houve nenhuma tentativa de reidentificar pessoas reais, nem para testes. A análise de k-anonimato (notebook 02) mede o risco de reidentificação para reduzi-lo e não tenta identificar ninguém. Os usuários do sistema (operador e gestor) são contas de teste fictícias.

Os CSVs **não** estão no repositório (`data/raw/` está no `.gitignore`). Veja [data/README.md](data/README.md) para obtê-los;
o script confere o SHA-256 de cada arquivo contra a versão usada no treino.

## 3. Arquitetura

```mermaid
flowchart LR
    U["Navegador<br/>React + Vite + TS"] -->|"HTTPS /api<br/>JWT Bearer"| N["nginx<br/>(frontend)"]
    N -->|/api| B["Back-end<br/>Spring Boot 3 · Java 21"]
    B -->|"HTTP interno<br/>X-Service-Token"| M["model-service<br/>FastAPI + model.joblib"]
    B -->|"JDBC · sslmode=require<br/>Flyway"| DB[("PostgreSQL<br/>Supabase sa-east-1<br/>ou Postgres local")]
    subgraph Offline["Pipeline de dados e ML (Python)"]
        R["CSVs Olist"] --> P["ml/prepare_data.py<br/>junção, qualidade,<br/>pseudonimização"]
        P --> T["ml/train.py<br/>ml/evaluate.py"]
        T -->|"model.joblib<br/>metadata.json<br/>input_schema.json"| M
    end
```

- O **front-end fala só com o back-end**. O model-service não tem porta pública, e o banco só é acessado pelo Spring.
- O **Supabase é usado só como PostgreSQL hospedado**. Autenticação, autorização, CRUD e regras de negócio estão no
  Spring. Não usamos Supabase Auth, PostgREST, SDK no front-end nem Row Level Security.
- As **tabelas são criadas pelo Flyway** (`backend/src/main/resources/db/`), nunca pelo painel.

```
data/            scripts de obtenção dos dados (raw/ e processed/ fora do Git)
ml/              prepare_data, quality_rules, catalogo, privacidade, train, validacao_temporal, evaluate
notebooks/       01_eda · 02_governanca_qualidade · 03_modelagem · 04_explicabilidade (executados)
reports/         relatórios e figuras gerados pelo código (números citados na documentação)
model-service/   FastAPI + artefatos do modelo + testes
backend/         Spring Boot (controller, service, repository, dto, entity, mapper, exception, security, config)
frontend/        React + Vite + TypeScript, servido por nginx no Docker
docs/            governança, model card, API, linhagem e catálogo de dados (.md e .csv)
```

📄 [docs/documentacao_sistema.pdf](docs/documentacao_sistema.pdf): Documentação completa do sistema (arquitetura, banco, API, segurança, modelo, governança, testes e limitações).

## 4. Resultados do modelo

Detalhes, justificativas e gráficos nos notebooks [03](notebooks/03_modelagem.ipynb) e
[04](notebooks/04_explicabilidade.ipynb) e no [model card](docs/model_card.md). Todos os números abaixo saíram do código, rodado sobre os dados reais.

- **População:** 96.203 pedidos entregues entre jan/2017 e ago/2018; **6,79%** atrasaram.
- **Divisão temporal:** treino de jan/2017 a mar/2018 (64.053 pedidos, 7,98% de atraso) e teste de abr a ago/2018
  (32.150 pedidos, 4,42%). O modelo sempre é avaliado em meses que não viu.
- **Modelo:** Gradient Boosting (`HistGradientBoostingClassifier`) com `class_weight="balanced"`, dentro de um único
  Pipeline (derivação de features → `ColumnTransformer` → classificador). Foi escolhido por **validação temporal** dentro
  do treino, entre Dummy, Regressão Logística, SVM linear, Árvore de Decisão, Random Forest e Gradient Boosting.
- **Métrica principal:** PR-AUC (a classe positiva é rara). **Métrica operacional:** F2 no limiar, porque deixar passar um
  atraso custa mais que um alarme falso.

| No teste (abr–ago/2018) | Modelo | Dummy |
|---|---|---|
| PR-AUC | **0,084** | 0,044 |
| ROC-AUC | 0,679 | 0,500 |
| Recall no limiar (atrasos encontrados) | 76,1% | 0% |
| Pedidos sinalizados (médio + alto) | 51,4% | — |

| Faixa (teste) | % dos pedidos | Taxa real de atraso | Parcela de todos os atrasos |
|---|---|---|---|
| Baixo | 48,6% | 2,2% | 23,9% |
| Médio | 32,1% | 5,5% | 39,8% |
| Alto | 19,3% | 8,3% | 36,4% |

**Leitura honesta:** o modelo **ordena** o risco cerca de 2× melhor que o acaso. A faixa baixa tem metade da taxa média de
atraso e a alta quase o dobro. Ele não acerta pedido a pedido: o atraso depende muito do que acontece depois da compra.
A primeira versão usava o **mês** da compra e parecia muito melhor na validação cruzada embaralhada (PR-AUC ~0,28), mas
não generalizava para meses futuros. O diagnóstico e a correção, feitos sem usar o teste, estão no [notebook 03](notebooks/03_modelagem.ipynb).

**Explicabilidade:** a importância global é medida por permutation importance (o prazo prometido e a UF do cliente
dominam) e comparada com SHAP. Cada predição traz os 3 principais fatores em linguagem simples, por exemplo
"vendedor e cliente em UFs diferentes (~1932 km) (+)". Em 93% de 200 pedidos analisados, o fator principal está entre os 3 principais do SHAP.

## 5. Limitações

- O sinal disponível na compra é fraco. Metade dos pedidos é sinalizada para encontrar 3/4 dos atrasos, por isso a faixa
  média pede só uma ação barata (acompanhar a postagem).
- O escore não é uma probabilidade calibrada. O `class_weight` infla a escala, então a interface mostra a **faixa** e chama
  o número de "escore".
- A taxa de atraso varia muito por mês (de ~1% a ~19%). É preciso monitorar e retreinar.
- O ganho de ~2× é a média do teste. Mês a mês o lift vai de 6,6 (jun/2018) a 0,95 (ago/2018), quando o modelo não ordenou
  melhor que o acaso (`reports/desempenho_mensal_teste.csv`).
- A faixa alta foi pensada para 10% dos pedidos, mas reuniu 19,3% no teste: o corte fixo precisa ser recalculado em uso real.
- Rotas longas (Norte e Nordeste) recebem mais falsos positivos. O fator é logístico e é monitorado
  (`reports/analise_erros.csv`).
- O modelo foi treinado só com pedidos entregues, de um marketplace, em 2017–2018.

## 6. LGPD e governança

Resumo; as análises de qualidade e de k-anonimato estão no [notebook 02](notebooks/02_governanca_qualidade.ipynb).

- **Finalidade e necessidade:** o modelo usa 13 campos do pedido. CEP, cidade, coordenadas, nome e comentários foram
  **removidos**. O CEP foi **generalizado** para UF e região, e os IDs **pseudonimizados** com HMAC-SHA256 e um salt guardado
  fora do repositório. A análise de k-anonimato mostrou que CEP + data/hora deixava 99,45% dos pedidos únicos; com
  UF + mês + dia da semana, são 0,18%.
- **Catálogo:** 85 colunas com origem, tipo, valores válidos, responsável, % de faltantes, classificação LGPD e
  confidencialidade ([docs/catalogo_dados.csv](docs/catalogo_dados.csv)).
- **Qualidade:** 36 regras (24 no nível do pedido e 12 nas tabelas brutas) com relatório antes e depois do tratamento. As 18 que valem para um pedido individual são
  reimplementadas na API Java (Bean Validation) e no model-service.
- **Segurança:**
  - Banco no Brasil (Supabase sa-east-1), com TLS em trânsito e criptografia em repouso.
  - Senhas em BCrypt, tokens JWT e credenciais só no `.env`.
  - Log de auditoria append-only.
  - Exportação mascarada: região, mês e faixa de valor.
- **Papéis:** Data Owner, Data Steward, Data Custodian, controlador, operador, encarregado e a matriz de acesso
  (papéis × recursos) estão em [docs/governanca.md](docs/governanca.md).
- **Perfis de acesso:** `OPERADOR` vê só as análises que registrou; `GESTOR` vê o histórico geral, a auditoria e o
  dashboard, exporta dados mascarados, gerencia usuários e decide revisões. O gestor não decide uma revisão que ele
  mesmo pediu, nem de uma análise que ele mesmo registrou.
- **Direitos do titular:** revisão humana de decisão automatizada (art. 20) em até 15 dias, registrada e mantida por 5 anos ([aviso de privacidade](frontend/src/paginas/Privacidade.tsx)).
- **Linhagem:** do CSV (SHA-256) até a predição, que guarda a versão do modelo e a entrada exata
  ([docs/linhagem.md](docs/linhagem.md); hashes dos arquivos em [reports/linhagem_dados.json](reports/linhagem_dados.json)).

## 7. Como executar

### 7.1 Pré-requisitos
Python 3.12+ · Java 21 (o Maven vem pelo `mvnw`) · Node 20+ · Docker Desktop (opcional, para o `docker compose`).

### 7.2 Variáveis de ambiente
```bash
cp .env.example .env        # e preencha os valores (o .env NUNCA vai para o Git)
```

| Variável | Para quê |
|---|---|
| `SALT_PSEUDONIMIZACAO` | segredo do HMAC que pseudonimiza IDs no pipeline de dados |
| `SPRING_DATASOURCE_URL` / `_USERNAME` / `_PASSWORD` | conexão JDBC com o Supabase (ou com o Postgres local) |
| `POSTGRES_DB` / `_USER` / `_PASSWORD` | Postgres local opcional (`docker compose --profile local`) |
| `JWT_SECRET`, `JWT_EXPIRACAO_MINUTOS`, `JWT_REFRESH_EXPIRACAO_DIAS` | assinatura e validade dos tokens |
| `CORS_ORIGENS` | origens do front-end autorizadas |
| `MODEL_SERVICE_URL`, `MODEL_SERVICE_TOKEN` | endereço e token interno do model-service |
| `SEED_OPERADOR_*`, `SEED_GESTOR_*` | usuários de teste criados na primeira subida |

### 7.3 Configurar o Supabase (banco)
1. Em <https://supabase.com>, crie um projeto na região **South America (São Paulo) — sa-east-1** e anote a senha do banco.
2. No painel, vá em **Connect → Session pooler → JDBC**.
3. No `.env`, preencha:
   - `SPRING_DATASOURCE_URL=jdbc:postgresql://<host-do-pooler>:5432/postgres?sslmode=require`
   - `SPRING_DATASOURCE_USERNAME=postgres.<project-ref>`
   - `SPRING_DATASOURCE_PASSWORD=<senha>`
4. **Não crie tabelas no painel.** Na primeira subida do back-end, o Flyway cria tudo e o seed cria os usuários de teste.

> ⚠️ **O plano gratuito do Supabase pausa o projeto depois de ~7 dias sem uso.** Reative-o no painel (**Restore project**)
> **antes de usar o sistema**. Sem internet, use o Postgres local (seção 7.6).

### 7.4 Dados e modelo (Python)
```bash
python -m venv .venv && .venv\Scripts\activate          # Linux/Mac: source .venv/bin/activate
pip install -r ml/requirements.txt
python data/download_data.py --de "<pasta com os 9 CSVs>"  # ou --kaggle
python ml/prepare_data.py        # junção, tratamento, pseudonimização
python ml/quality_rules.py       # relatório de qualidade antes/depois
python ml/catalogo.py            # catálogo de dados
python ml/privacidade.py         # k-anonimato
python ml/train.py               # comparação, busca, limiar, artefatos (~5 min)
python ml/evaluate.py            # teste e explicabilidade
jupyter nbconvert --to notebook --execute --inplace notebooks/*.ipynb   # notebooks do zero
```
Os artefatos do modelo já estão versionados em `model-service/artifacts/`. Para só rodar o sistema, este passo não é necessário.

### 7.5 Rodar sem Docker (3 terminais)
```bash
cd model-service && python -m uvicorn app.main:app --port 8000   # docs em :8000/docs
cd backend && ./mvnw spring-boot:run                              # Swagger em :8080/swagger-ui.html
cd frontend && npm install && npm run dev                         # http://localhost:5173
```

### 7.6 Rodar com Docker
```bash
docker compose up --build                     # banco = Supabase do .env
docker compose --profile local up --build     # + Postgres local (troque a URL do .env, ver .env.example)
```
Front-end em <http://localhost:8081> · Swagger em <http://localhost:8080/swagger-ui.html>.

### 7.7 Testes
```bash
cd backend && ./mvnw test              # 29 testes: MockMvc + H2 (nunca o Supabase) e Mockito
cd model-service && python -m pytest   # 24 testes
cd frontend && npm run build           # checagem de tipos + build
```

### 7.8 Como se autenticar
As rotas, os perfis e o formato de erro estão em [docs/api.md](docs/api.md).

- **Pela interface:** entre com um dos usuários de teste documentados no `.env.example` (um operador e um gestor).
- **Pelo Swagger:**
  1. Chame `POST /api/auth/login` e copie o `accessToken`.
  2. Clique em **Authorize** e cole o token.
  3. O token vale 30 minutos. Para renovar, use `POST /api/auth/refresh` com o `refreshToken`.

**Fluxo de uso:** login como operador → Nova análise → resultado (faixa, fatores, aviso) → Solicitar revisão
humana → login como gestor → Revisões (decidir) → Auditoria (histórico, filtros, log de acessos, exportação) → Dashboard.

## 8. Divisão do trabalho

Cada integrante é dono de uma área e também contribuiu em outra, para que todos conheçam o sistema inteiro.

| Integrante | Área principal | Também fez |
|---|---|---|
| **Italo** | Dados e governança: junção, regras de qualidade, governança, linhagem | DTOs e validações do back-end, página de privacidade |
| **Frazão** | Modelo de IA: treino, validação temporal, notebooks 01 e 03 | integração back-end ↔ model-service, testes do back-end, página de transparência |
| **Nicolas** | Back-end: entidades, Flyway, JWT/segurança | notebook 02 (governança e k-anonimato), avaliação do modelo, telas de gestão |
| **João** | model-service (FastAPI) e front-end | explicabilidade/SHAP, revisão humana, auditoria e relatórios no back-end, Docker |


## 9. Uso de IA generativa

Declaração conforme a Resolução nº 005/2026 (CONSUP) da UNIFSA.

- **Ferramenta:** usamos o Claude (Anthropic), incluindo o Claude Code, como apoio ao desenvolvimento: escrita e revisão de código (back-end, model-service e front-end), testes automatizados e redação da documentação.
- **Decisões do grupo:** o alvo (pedido entregue depois da data prometida), a divisão temporal treino/teste, as métricas (PR-AUC e F2), o limiar, as faixas de risco e as escolhas de LGPD (minimização, pseudonimização, k-anonimato, revisão humana, perfis de acesso) foram decididos e validados por nós, com apoio da ferramenta.
- **Auditoria final:** usamos o Claude Code também para conferir o projeto contra o enunciado e corrigir o que faltava (tratamento de erros da API, IP na auditoria, regra do revisor, documentação no Swagger e análise mensal do teste).
- **Revisão:** revisamos o código e a documentação.
- **Outras tarefas:** além de código, testes e documentação, a ferramenta ajudou no polimento visual do front-end, na configuração do ambiente de execução e na revisão do projeto contra o enunciado.
- **Responsabilidade:** o grupo é capaz de explicar e defender todo o conteúdo entregue.
- **Origem dos números:** os valores citados na documentação são produzidos pelo código executado sobre os dados reais e estão em reports/; não foram digitados manualmente.

## 10. Referências e terceiros

- **Dados:** Olist, Brazilian E-Commerce Public Dataset (CC BY-NC-SA 4.0).
- **Python:** pandas, NumPy, scikit-learn, joblib, matplotlib, SHAP, PyArrow, python-dotenv, Jupyter, FastAPI, Uvicorn,
  Pydantic, pytest, httpx (versões em `ml/requirements.txt` e `model-service/requirements.txt`).
- **Java:** Spring Boot 3.5 (Web, Data JPA, Security, Validation, Actuator, Cache), Hibernate, Flyway, PostgreSQL JDBC,
  jjwt, springdoc-openapi (Apache 2.0), Caffeine, H2, JUnit 5, Mockito, AssertJ.
- **Front-end:** React 19, React Router, Vite, TypeScript, nginx.
- **Infra:** Docker, Supabase (só como PostgreSQL hospedado), Vercel (hospedagem do front de demonstração, sem
  back-end), Git e GitHub.
- **IA:** Claude e Claude Code (Anthropic), ver seção 9.
- **Código de terceiros no repositório:** Apache Maven Wrapper 3.3.4 (`backend/mvnw`, `backend/mvnw.cmd` e
  `backend/.mvn/wrapper/`), da Apache Software Foundation, licença
  [Apache 2.0](https://www.apache.org/licenses/LICENSE-2.0). Não há outros trechos de código de terceiros copiados além
  das bibliotecas listadas.
- **Legislação:** Lei 13.709/2018 (LGPD), arts. 5º, 6º, 7º, 12, 13, 18, 19, 20, 33, 37 a 41 e 48; Lei 12.965/2014 (Marco Civil), art. 15; CDC,
  art. 27.
- **Métodos:** Lundberg & Lee (2017), *A Unified Approach to Interpreting Model Predictions* (SHAP); Bergstra & Bengio
  (2012), *Random Search for Hyper-Parameter Optimization*; Mitchell et al. (2019), *Model Cards for Model Reporting*;
  Sweeney (2002), *k-Anonymity*.
