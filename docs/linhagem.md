# Linhagem dos dados

> Linhagem é a resposta para *"de onde veio este número?"*. Para qualquer predição gravada no banco,
> conseguimos voltar até o CSV original: predição → versão do modelo → versão dos dados de treino →
> hash de cada arquivo bruto.

## Diagrama

```mermaid
flowchart LR
    subgraph BRUTO["1 · Dado bruto"]
        K["Kaggle olistbr/brazilian-ecommerce<br/>9 CSVs · CC BY-NC-SA 4.0"]
        R["data/raw/*.csv<br/>SHA-256 em reports/linhagem_dados.json"]
        K -->|data/download_data.py<br/>confere hash| R
    end

    subgraph TRATADO["2 · Dado tratado  (dados-v1.0.0)"]
        PB["pedidos_brutos.parquet<br/>99.441 pedidos · junção sem tratamento"]
        PT["pedidos_tratados.parquet<br/>96.203 pedidos · IDs com HMAC-SHA256 + salt"]
        CU["centroides_uf.json<br/>mediana lat/long por UF"]
        QR["reports/relatorio_qualidade.md<br/>regras antes × depois"]
    end

    subgraph TREINO["3 · Treino  (fase 2)"]
        SPLIT["divisão temporal<br/>treino ≤ mar/2018 · teste abr–ago/2018"]
        CV["StratifiedKFold + comparação de modelos"]
    end

    subgraph MODELO["4 · Modelo  (modelo-vX.Y.Z)"]
        J["model.joblib<br/>Pipeline completo"]
        M["metadata.json<br/>versão, métricas, limiar, faixas,<br/>versao_dados, hash dos dados"]
        S["input_schema.json"]
    end

    subgraph PRED["5 · Predição  (produção)"]
        MS["model-service FastAPI<br/>POST /predict"]
        BE["back-end Spring<br/>valida (mesmas regras)"]
        DB[("Supabase Postgres sa-east-1<br/>tabela predicao:<br/>versao_modelo + data/hora")]
    end

    R -->|ml/prepare_data.py| PB
    R -->|ml/prepare_data.py| CU
    PB -->|tratar + pseudonimizar| PT
    PB & PT -->|ml/quality_rules.py| QR
    PT --> SPLIT --> CV -->|ml/train.py| J
    CU -->|embutido no Pipeline| J
    J --- M --- S
    J -->|carregado na subida| MS
    S -->|valida entrada| MS
    BE -->|HTTP interno| MS
    MS -->|escore de risco, faixa, fatores, versão| BE
    BE -->|INSERT nunca UPDATE| DB
```

## Pseudonimização

`prepare_data.pseudonimizar` substitui os IDs de pedido, cliente (`customer_unique_id`) e vendedor por
**HMAC-SHA256 com salt**, truncado em 16 caracteres hexadecimais (64 bits), com os prefixos `P`, `C` e `V`
(`pedido_id`, `cliente_id`, `vendedor_id`), como descrito em `docs/catalogo_dados.csv`.

O salt fica na variável de ambiente `SALT_PSEUDONIMIZACAO`, que `ml/config.py` lê do arquivo `.env` na raiz do
projeto. O `.env` está no `.gitignore`; o `.env.example` traz só um valor de exemplo. Sem o salt, ou com o valor
de exemplo, o `prepare_data.py` para com erro.

## Versão de cada etapa

| Etapa | Identificador da versão | Onde está registrado | Como muda |
|---|---|---|---|
| Dado bruto | SHA-256 de cada um dos 9 CSVs | `reports/linhagem_dados.json` → `entradas` | só muda se a fonte mudar; `download_data.py` acusa divergência |
| Dado tratado | `VERSAO_DADOS` = **`dados-v1.0.0`** + SHA-256 do parquet | `ml/config.py`; `reports/linhagem_dados.json` → `saidas` | sobe a versão sempre que a lógica de `prepare_data.py` mudar |
| Regras de qualidade | commit do `ml/quality_rules.py` | Git | mudança de regra exige mudança equivalente na API (seção 7.1 da governança) |
| Treino | semente, período de treino/teste, hiperparâmetros | `metadata.json` (fase 2) | cada treino gera um metadata novo |
| Modelo | `versao_modelo` (ex.: `modelo-v1.0.0`) | `metadata.json`; também em `GET /model-info` | sobe ao retreinar ou trocar o limiar ou as faixas |
| Predição | `versao_modelo` + `data_hora` em cada linha de `predicao` | banco (fase 4) | imutável: cada execução cria uma linha nova |

## Como auditar uma predição (passo a passo)

1. No banco, a linha de `predicao` tem `versao_modelo = modelo-v1.0.0` e a data/hora.
2. O `metadata.json` daquela versão informa `versao_dados = dados-v1.0.0` e o SHA-256 da base de treino.
3. `reports/linhagem_dados.json` dessa versão de dados lista o SHA-256 de cada CSV bruto.
4. `python data/download_data.py` confirma se os CSVs locais são os mesmos; `python ml/prepare_data.py`
   reproduz a base tratada (o hash deve bater, com o mesmo salt).

## Transformações por etapa (resumo)

| De → Para | Script | O que acontece |
|---|---|---|
| CSVs → junção bruta | `prepare_data.montar_pedidos` | agrega itens e pagamentos por pedido; liga cliente, vendedor e produto; mantém colunas pós-compra com prefixo `pos_` |
| junção bruta → tratada | `prepare_data.tratar` | população B, janela temporal, correções de domínio, alvo, pseudonimização e remoção de quase-identificadores (ver `reports/tratamento_passos.csv`) |
| geolocation → centroides | `prepare_data.centroides_uf` | descarta pontos fora do Brasil; mediana por UF |
| tratada → features | `olist_features.DerivarFeatures` (dentro do Pipeline) | prazo, dia da semana, mês, mesma UF, região, distância, frete/valor |
| features → modelo | `ml/train.py` (fase 2) | Pipeline + ColumnTransformer + classificador; artefatos em `model-service/artifacts/` |
| pedido do usuário → predição | back-end → model-service | valida, prevê, grava linha nova com a versão |
