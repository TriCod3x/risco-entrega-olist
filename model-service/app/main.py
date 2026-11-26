"""model-service — microserviço INTERNO que serve o modelo de risco de atraso.

Endpoints:
  GET  /health      -> verificação de vida (usado pelo healthcheck do Docker)
  GET  /model-info  -> metadata.json (versão, métricas, limiar, faixas, features)
  POST /predict     -> {probabilidade, classe, faixa_risco, mensagem, principais_fatores[], versao_modelo, aviso}

Quem chama: SÓ o back-end Spring, pela rede interna do Docker (a porta não é publicada).
Defesa extra: se MODEL_SERVICE_TOKEN estiver definido, toda chamada (exceto /health)
precisa do cabeçalho X-Service-Token com o mesmo valor.

DLP: o serviço não registra o conteúdo dos pedidos em log — só faixa, versão e latência.
"""
from __future__ import annotations

import hmac
import logging
import os
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from .modelo import carregar
from .validacao import PedidoEntrada, validar_regras

log = logging.getLogger("model-service")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

@asynccontextmanager
async def ciclo_de_vida(_: FastAPI):
    m = carregar()  # carrega o modelo UMA vez, na subida (falha cedo se o artefato estiver quebrado)
    log.info("modelo carregado: %s (limiar %.3f, corte alto %.3f)", m.versao, m.limiar, m.corte_alto)
    yield


app = FastAPI(
    lifespan=ciclo_de_vida,
    title="model-service — risco de atraso (Olist, variante B)",
    description="Serviço interno de predição. Recebe o pedido no formato original e devolve escore, faixa de "
                "risco e os principais fatores em linguagem simples.",
    version="1.0.0",
)


# ----------------------------------------------------------------------------- erros
def corpo_erro(status: int, erro: str, mensagem: str, campos: list | None = None) -> dict:
    """Mesmo formato de erro do back-end Java (timestamp, status, erro, mensagem, campos)."""
    return {"timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"), "status": status,
            "erro": erro, "mensagem": mensagem, "campos": campos or []}


@app.exception_handler(RequestValidationError)
async def erro_de_tipo(_: Request, exc: RequestValidationError):
    campos = [{"campo": ".".join(str(x) for x in e["loc"] if x != "body"), "mensagem": e["msg"], "regra": "tipo"}
              for e in exc.errors()]
    return JSONResponse(status_code=422, content=corpo_erro(422, "Unprocessable Entity", "Entrada inválida", campos))


@app.exception_handler(HTTPException)
async def erro_http(_: Request, exc: HTTPException):
    return JSONResponse(status_code=exc.status_code, content=corpo_erro(exc.status_code, "Erro", str(exc.detail)))


@app.exception_handler(Exception)
async def erro_inesperado(_: Request, exc: Exception):
    log.exception("erro inesperado")  # detalhe só no log interno; nunca stack trace na resposta
    return JSONResponse(status_code=500, content=corpo_erro(500, "Internal Server Error", "Erro interno no serviço do modelo"))


# ----------------------------------------------------------------------------- segurança
def verificar_token(x_service_token: str | None = Header(default=None)):
    esperado = os.getenv("MODEL_SERVICE_TOKEN", "")
    if esperado and not (x_service_token and hmac.compare_digest(x_service_token, esperado)):
        raise HTTPException(status_code=401, detail="token de serviço ausente ou inválido")


# ----------------------------------------------------------------------------- endpoints
@app.get("/health", tags=["infra"])
def health():
    m = carregar()
    return {"status": "ok", "versao_modelo": m.versao}


@app.get("/model-info", tags=["modelo"], dependencies=[Depends(verificar_token)])
def model_info():
    meta = dict(carregar().metadata)
    meta.pop("baseline_explicacao", None)  # detalhe interno, não interessa ao consumidor
    return meta


@app.get("/input-schema", tags=["modelo"], dependencies=[Depends(verificar_token)])
def input_schema():
    """Campos, tipos e valores válidos — o back-end/front-end usa para montar os selects."""
    return carregar().schema


@app.post("/predict", tags=["modelo"], dependencies=[Depends(verificar_token)])
def predict(pedido: PedidoEntrada):
    m = carregar()
    erros = validar_regras(pedido, m.schema)
    if erros:
        return JSONResponse(status_code=422, content=corpo_erro(422, "Unprocessable Entity",
                                                                "O pedido viola regras de qualidade de dados", erros))
    t0 = time.perf_counter()
    dados = pedido.model_dump()
    dados["data_compra"] = pedido.data_compra.replace(tzinfo=None).isoformat()
    dados["data_estimada_entrega"] = pedido.data_estimada_entrega.isoformat()
    r = m.prever(dados)
    log.info("predicao faixa=%s versao=%s %.1fms", r["faixa_risco"], r["versao_modelo"], 1000 * (time.perf_counter() - t0))
    return r
