"""Carregamento dos artefatos e predição.

O Pipeline salvo referencia o módulo `olist_features` e a explicação usa `explicacao`.
Os dois vivem em ml/ (fonte única). No Docker eles são copiados para /app; rodando local,
acrescentamos ../ml ao sys.path.
"""
from __future__ import annotations

import json
import os
import sys
from functools import lru_cache
from pathlib import Path

RAIZ_SERVICO = Path(__file__).resolve().parents[1]
_ml_local = RAIZ_SERVICO.parent / "ml"
if _ml_local.exists() and str(_ml_local) not in sys.path:
    sys.path.insert(0, str(_ml_local))

import joblib  # noqa: E402
import pandas as pd  # noqa: E402

import explicacao  # noqa: E402,F401  (também garante que olist_features é importável)
import olist_features  # noqa: E402,F401

ARTEFATOS = Path(os.getenv("MODEL_ARTIFACTS_DIR", RAIZ_SERVICO / "artifacts"))


class Modelo:
    def __init__(self, pasta: Path = ARTEFATOS):
        self.pipeline = joblib.load(pasta / "model.joblib")
        self.metadata = json.loads((pasta / "metadata.json").read_text(encoding="utf-8"))
        self.schema = json.loads((pasta / "input_schema.json").read_text(encoding="utf-8"))
        self.versao = self.metadata["versao_modelo"]
        self.limiar = float(self.metadata["limiar"])
        self.corte_alto = float(self.metadata["corte_alto"])
        self.mensagens = {f["faixa"]: f["mensagem"] for f in self.metadata["faixas"]}
        # consistência: o schema tem exatamente os campos que o Pipeline espera
        if list(self.schema["campos"]) != list(self.metadata["features_entrada"]):
            raise RuntimeError("input_schema.json e metadata.json divergem nas features de entrada")

    def faixa(self, p: float) -> str:
        if p >= self.corte_alto:
            return "alto"
        if p >= self.limiar:
            return "medio"
        return "baixo"

    def prever(self, pedido: dict) -> dict:
        X = pd.DataFrame([pedido])[self.metadata["features_entrada"]]
        X["data_compra"] = pd.to_datetime(X["data_compra"])  # já chega sem fuso (ver main.py)
        X["data_estimada_entrega"] = pd.to_datetime(X["data_estimada_entrega"])
        p = float(self.pipeline.predict_proba(X)[0, 1])
        faixa = self.faixa(p)
        fatores = explicacao.principais_fatores(self.pipeline, X, self.metadata["baseline_explicacao"], top=3)[0]
        return {
            "probabilidade": round(p, 4),
            "classe": int(p >= self.limiar),
            "faixa_risco": faixa,
            "mensagem": self.mensagens[faixa],
            "principais_fatores": fatores,
            "versao_modelo": self.versao,
            "aviso": "Apoio à decisão: o número é um escore de risco para priorizar pedidos, não a chance exata "
                     "de atraso. A decisão final é de uma pessoa, e é possível solicitar revisão humana.",
        }


@lru_cache(maxsize=1)
def carregar() -> Modelo:
    return Modelo()
