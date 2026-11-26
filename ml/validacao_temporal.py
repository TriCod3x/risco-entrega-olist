"""Fase 2 — Diagnóstico: a validação cruzada estratificada é otimista? (só com o TREINO)

Uso:  python ml/validacao_temporal.py

Motivação: o StratifiedKFold embaralha pedidos de todos os meses entre as dobras. Se uma feature
captura um evento de um mês específico (ex.: pico de atrasos em fev–mar/2018), a dobra de
validação "já viu" aquele mês no treino e o resultado fica otimista. No uso real o modelo
prevê meses FUTUROS.

Validação temporal (walk-forward), sem tocar no teste:
  bloco 1: treina com compras até 2017-09  -> valida em 2017-10 a 2017-12
  bloco 2: treina com compras até 2017-12  -> valida em 2018-01 a 2018-03
Como a taxa de atraso muda entre blocos, a métrica comparável é o LIFT da PR-AUC
(PR-AUC / taxa base do bloco; 1,0 = igual ao acaso).

Compara conjuntos de features: todas x sem mês x sem mês e dia da semana. Saída:
reports/validacao_temporal.csv
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C  # noqa: E402
import olist_features as OF  # noqa: E402
import train as T  # noqa: E402

BLOCOS = [("2017-10-01", "2018-01-01"), ("2018-01-01", "2018-04-01")]

CONJUNTOS = {
    "todas as features": [],
    "sem mês da compra": ["mes_compra"],
    "sem mês e sem dia da semana": ["mes_compra", "dia_semana_compra"],
}

MODELOS = {
    "Gradient Boosting (sem balancear)": HistGradientBoostingClassifier(random_state=T.SEMENTE),
    "Regressão Logística": LogisticRegression(class_weight="balanced", max_iter=3000),
}


def pipeline_sem(modelo, cent, remover):
    """Mesmo Pipeline do train.py, removendo features categóricas do ColumnTransformer."""
    pipe = T.montar_pipeline(clone(modelo), cent)
    prep = pipe.named_steps["preparar"]
    novas = []
    for nome, trans, cols in prep.transformers:
        novas.append((nome, trans, [c for c in cols if c not in remover]))
    prep.transformers = novas
    return pipe


def main() -> None:
    df, cent = T.carregar()
    treino, _ = T.dividir(df)  # o teste NÃO é usado aqui
    linhas = []
    for mnome, modelo in MODELOS.items():
        for cnome, remover in CONJUNTOS.items():
            # (a) StratifiedKFold embaralhado, como na comparação
            X, y = T.xy(treino)
            p = cross_val_predict(pipeline_sem(modelo, cent, remover), X, y,
                                  cv=StratifiedKFold(5, shuffle=True, random_state=T.SEMENTE), method="predict_proba", n_jobs=-1)[:, 1]
            linhas.append({"modelo": mnome, "features": cnome, "validacao": "StratifiedKFold (embaralhado)",
                           "pr_auc": average_precision_score(y, p), "taxa_base": y.mean(), "roc_auc": roc_auc_score(y, p)})
            # (b) walk-forward temporal
            for ini, fim in BLOCOS:
                tr = treino[treino["data_compra"] < ini]
                va = treino[(treino["data_compra"] >= ini) & (treino["data_compra"] < fim)]
                Xtr, ytr = T.xy(tr)
                Xva, yva = T.xy(va)
                pipe = pipeline_sem(modelo, cent, remover).fit(Xtr, ytr)
                pv = pipe.predict_proba(Xva)[:, 1]
                linhas.append({"modelo": mnome, "features": cnome, "validacao": f"temporal {ini[:7]}..{fim[:7]}",
                               "pr_auc": average_precision_score(yva, pv), "taxa_base": yva.mean(), "roc_auc": roc_auc_score(yva, pv)})
            print(f"  {mnome} | {cnome}: ok", flush=True)
    r = pd.DataFrame(linhas)
    r["lift_pr_auc"] = r["pr_auc"] / r["taxa_base"]
    r.round(4).to_csv(C.REPORTS / "validacao_temporal.csv", index=False)
    resumo = r.assign(tipo=np.where(r.validacao.str.startswith("temporal"), "temporal (média dos 2 blocos)", "StratifiedKFold")) \
        .groupby(["modelo", "features", "tipo"])[["lift_pr_auc", "roc_auc"]].mean().unstack("tipo").round(3)
    print(resumo.to_string())


if __name__ == "__main__":
    main()
