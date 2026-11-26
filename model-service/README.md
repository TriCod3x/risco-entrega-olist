# model-service

Microsserviço **interno** (FastAPI) que serve o modelo de risco de atraso. Quem chama é **só o back-end
Spring**, pela rede interna do Docker. A porta não é publicada para o navegador, e o front-end nunca fala com ele.

O Java não lê `.joblib`, por isso o modelo fica atrás deste serviço HTTP.

## Endpoints

| Método | Rota | Para quê | Token |
|---|---|---|---|
| GET | `/health` | healthcheck do Docker | não |
| GET | `/model-info` | `metadata.json`: versão, métricas, limiar, faixas, features (sem o baseline interno) | sim* |
| GET | `/input-schema` | `input_schema.json`: campos, tipos e valores válidos (para os selects) | sim* |
| POST | `/predict` | prevê um pedido | sim* |
| GET | `/docs` | Swagger gerado pelo FastAPI | — |

\* Se a variável `MODEL_SERVICE_TOKEN` estiver definida, o back-end precisa enviar o cabeçalho
`X-Service-Token`. É uma defesa extra, além do isolamento de rede.

### POST /predict

Entrada no **formato original**: os mesmos 13 campos do `artifacts/input_schema.json`.

```json
{
  "data_compra": "2018-05-10T14:30:00", "data_estimada_entrega": "2018-05-22",
  "uf_cliente": "AL", "uf_vendedor": "SP", "categoria_principal": "moveis_decoracao",
  "qtd_itens": 2, "qtd_vendedores": 1, "valor_produtos": 250, "valor_frete": 60,
  "peso_total_g": 8000, "volume_total_cm3": 40000, "tipo_pagamento": "boleto", "parcelas": 1
}
```

Resposta 200:

```json
{
  "probabilidade": 0.8329,
  "classe": 1,
  "faixa_risco": "alto",
  "mensagem": "Alto risco de atraso: considere priorizar o envio e avisar o cliente proativamente.",
  "principais_fatores": [
    {"fator": "local_cliente", "descricao": "cliente em AL (Nordeste)", "direcao": "+", "contribuicao": 0.1465,
     "texto": "cliente em AL (Nordeste) (+)"},
    {"fator": "distancia", "descricao": "vendedor e cliente em UFs diferentes (~1932 km)", "direcao": "+", "contribuicao": 0.0737,
     "texto": "vendedor e cliente em UFs diferentes (~1932 km) (+)"},
    {"fator": "frete", "descricao": "frete de R$ 60,00 (24% do valor)", "direcao": "+", "contribuicao": 0.0587,
     "texto": "frete de R$ 60,00 (24% do valor) (+)"}
  ],
  "versao_modelo": "modelo-v1.0.0",
  "aviso": "Apoio à decisão: ..."
}
```

- `probabilidade` é um **escore de risco**. O modelo foi treinado com `class_weight="balanced"`, que infla a escala,
  então o número não é a chance real de atraso (ver `docs/model_card.md`, seção 6).
- `classe = 1` quando o escore ≥ limiar; `faixa_risco` usa o limiar e o corte alto do `metadata.json`.
- `principais_fatores`: os 3 grupos de maior impacto, calculados por substituição pelo valor típico do treino (`ml/explicacao.py`).

Resposta 422 (mesmo formato de erro do back-end; cada erro cita o ID da regra de `docs/governanca.md` §7.1):

```json
{"timestamp": "...", "status": 422, "erro": "Unprocessable Entity",
 "mensagem": "O pedido viola regras de qualidade de dados",
 "campos": [{"campo": "uf_cliente", "mensagem": "valor 'XX' não permitido", "regra": "ACU-04"},
            {"campo": "parcelas", "mensagem": "parcelamento (> 1) só é permitido no cartão de crédito", "regra": "CON-04"}]}
```

## Validação (duas camadas)
1. **Tipos** (Pydantic, `app/validacao.py`): datas, números e texto. Campo **extra é rejeitado**, o que impede que
   uma coluna pós-compra (vazamento) entre por engano.
2. **Domínio e regras** (`validar_regras`), lidas do `input_schema.json`: valores válidos (UF, categoria, pagamento),
   mínimos, máximos e as regras cruzadas CON-01 a CON-04 e TEM-02.

## Rodar

```bash
# local (a partir da raiz do repositório, com o venv do projeto)
cd model-service
python -m pip install -r requirements-dev.txt
python -m uvicorn app.main:app --port 8000     # http://localhost:8000/docs
python -m pytest -q                              # 24 testes

# Docker (contexto = raiz, porque copia ml/olist_features.py e ml/explicacao.py)
docker build -f model-service/Dockerfile -t model-service .
docker run --rm -p 8000:8000 model-service
```

## Decisões
- **Fonte única do código de features:** `olist_features.py` e `explicacao.py` ficam em `ml/`. Localmente eles são
  importados de lá; no Docker o build copia os dois. O `model.joblib` referencia `olist_features.DerivarFeatures`.
- **Versões fixas** (`requirements.txt`) iguais às do treino. Um `joblib` do scikit-learn só é garantido na mesma versão.
- **Modelo carregado uma vez**, na subida (`lifespan`). Se o artefato estiver quebrado, o serviço nem sobe.
- **DLP:** o log registra só faixa, versão e latência, nunca os dados do pedido. Erros 500 não expõem stack trace.
- **Container sem root** (usuário `servico`) e com `HEALTHCHECK`.
