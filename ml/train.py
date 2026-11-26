"""Fase 2 — Treino do modelo de risco de atraso (Variante B).

Uso:  python ml/train.py         (depois de prepare_data.py)   ->   depois: python ml/evaluate.py

Etapas (cada uma grava um relatório em reports/):
  1. tabela de vazamento com evidência numérica ............ reports/vazamento.csv
  2. divisão TEMPORAL treino/teste (teste não é tocado aqui)
  3. comparação de modelos ................................. reports/comparacao_modelos.csv
       (a) StratifiedKFold + cross_validate em várias métricas (pedido pela disciplina)
       (b) validação TEMPORAL walk-forward dentro do treino  <- CRITÉRIO DE ESCOLHA
           (o StratifiedKFold mistura meses e se mostrou otimista: ml/validacao_temporal.py)
  4. desbalanceamento: class_weight="balanced" x nenhum ..... (dentro da comparação)
  5. busca de hiperparâmetros (RandomizedSearchCV nas dobras temporais)  reports/busca_hiperparametros.csv
  6. limiar e faixas a partir das predições em meses NÃO VISTOS do treino  reports/limiar_curva.csv
  7. artefatos: model-service/artifacts/{model.joblib, metadata.json, input_schema.json}

Princípio: o conjunto de TESTE (abr–ago/2018) é separado no início e só é usado no evaluate.py.
Todas as escolhas (modelo, hiperparâmetros, limiar, faixas) usam apenas o treino.
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import fbeta_score, make_scorer, precision_recall_curve, precision_score, roc_auc_score
from sklearn.model_selection import RandomizedSearchCV, StratifiedKFold, cross_val_predict, cross_validate
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.svm import LinearSVC
from sklearn.tree import DecisionTreeClassifier

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C  # noqa: E402
import explicacao as E  # noqa: E402
from olist_features import (COLUNAS_ENTRADA, FEATURES_CATEGORICAS, FEATURES_FORA_DO_MODELO,  # noqa: E402
                            FEATURES_NUMERICAS, DerivarFeatures)

SEMENTE = 42
VERSAO_MODELO = "modelo-v1.0.0"
N_FOLDS = 5
CAPACIDADE_ALTO = 0.10  # faixa "alto" = 10% dos pedidos de maior risco (capacidade de contato do atendimento)
# Validação temporal dentro do treino: treina com o passado, valida no bloco seguinte.
BLOCOS_TEMPORAIS = [("2017-10-01", "2018-01-01"), ("2018-01-01", "2018-04-01")]
BETA = 2  # F2: recall pesa 4x mais que precisão (ver docs/model_card.md, "Qual erro custa mais")

F2 = make_scorer(fbeta_score, beta=BETA, zero_division=0)
METRICAS_CV = {
    "pr_auc": "average_precision",
    "roc_auc": "roc_auc",
    "f2": F2,
    "recall": "recall",
    "precisao": make_scorer(precision_score, zero_division=0),
    "acuracia_balanceada": "balanced_accuracy",
    "acuracia": "accuracy",
}


# =========================================================================================
# Dados e divisão
# =========================================================================================
def carregar() -> tuple[pd.DataFrame, dict]:
    df = pd.read_parquet(C.DATA_PROCESSED / "pedidos_tratados.parquet")
    cent = json.loads((C.DATA_PROCESSED / "centroides_uf.json").read_text(encoding="utf-8"))["centroides"]
    return df, cent


def dividir(df: pd.DataFrame):
    """Divisão TEMPORAL: o modelo sempre prevê o futuro. Teste = compras a partir de abr/2018."""
    treino = df[df["data_compra"] < C.INICIO_TESTE].reset_index(drop=True)
    teste = df[df["data_compra"] >= C.INICIO_TESTE].reset_index(drop=True)
    return treino, teste


def blocos_temporais(treino: pd.DataFrame) -> list[tuple[np.ndarray, np.ndarray]]:
    """Dobras walk-forward como índices (formato aceito por cross_validate/RandomizedSearchCV)."""
    dobras = []
    for ini, fim in BLOCOS_TEMPORAIS:
        tr = np.where(treino["data_compra"] < ini)[0]
        va = np.where((treino["data_compra"] >= ini) & (treino["data_compra"] < fim))[0]
        dobras.append((tr, va))
    return dobras


def escore(pipe, X) -> np.ndarray:
    """Probabilidade da classe 1 (ou decision_function, para o SVM linear)."""
    if hasattr(pipe, "predict_proba"):
        return pipe.predict_proba(X)[:, 1]
    return pipe.decision_function(X)


def predizer_temporal(pipe, X, y, dobras):
    """Treina em cada passado e prevê o bloco seguinte; devolve (y, escore, bloco) concatenados."""
    from sklearn.base import clone
    ys, ps, bs = [], [], []
    for k, (tr, va) in enumerate(dobras):
        m = clone(pipe).fit(X.iloc[tr], y[tr])
        ys.append(y[va]); ps.append(escore(m, X.iloc[va])); bs.append(np.full(len(va), k))
    return np.concatenate(ys), np.concatenate(ps), np.concatenate(bs)


def xy(df: pd.DataFrame):
    return df[COLUNAS_ENTRADA].copy(), df[C.ALVO].astype(int).to_numpy()


# =========================================================================================
# 1. Vazamento
# =========================================================================================
def tabela_vazamento() -> pd.DataFrame:
    """Para cada coluna removida: motivo e EVIDÊNCIA — a AUC que ela sozinha teria para prever o
    alvo. Calculada na junção bruta (que ainda tem as colunas pós-compra), restrita à mesma
    população e ao período de TREINO. AUC 0,5 = não diz nada; perto de 1 = revela o alvo.
    Para comparação, a mesma medida é calculada para as features permitidas."""
    b = pd.read_parquet(C.DATA_PROCESSED / "pedidos_brutos.parquet")
    b = b[(b["pos_status"] == "delivered") & b["pos_data_entrega_cliente"].notna() & b["qtd_itens"].notna()
          & (b["data_compra"] >= C.INICIO_JANELA) & (b["data_compra"] < C.INICIO_TESTE)].copy()
    y = (b["pos_data_entrega_cliente"].dt.normalize() > b["data_estimada_entrega"]).astype(int)
    dias = lambda a, z: (b[z] - b[a]).dt.total_seconds() / 86400  # noqa: E731

    candidatas = [
        # coluna, tabela de origem, quando fica disponível, motivo, série numérica para a AUC
        ("order_delivered_customer_date", "orders", "na entrega",
         "é o próprio desfecho: entrega - estimada > 0 É o alvo", dias("data_estimada_entrega", "pos_data_entrega_cliente")),
        ("atraso real (entrega - estimada, em dias)", "derivada de orders", "na entrega",
         "qualquer cálculo com a data real de entrega é o alvo disfarçado", dias("data_estimada_entrega", "pos_data_entrega_cliente")),
        ("tempo real de entrega (entrega - compra)", "derivada de orders", "na entrega",
         "idem", dias("data_compra", "pos_data_entrega_cliente")),
        ("order_delivered_carrier_date (dias até o envio)", "orders", "no envio (dias depois)",
         "postagem tardia quase determina o atraso; não existe na hora da compra", dias("data_compra", "pos_data_envio_transportadora")),
        ("shipping_limit_date (dias até o limite de postagem)", "order_items", "após a aprovação",
         "é calculado como aprovação + N dias; depende da aprovação", dias("data_compra", "pos_prazo_postagem_vendedor")),
        ("order_approved_at (horas até a aprovação)", "orders", "minutos a dias depois",
         "a decisão é NO MOMENTO DA COMPRA; a aprovação chega depois (boleto: até dias). Se a decisão "
         "fosse movida para após a aprovação, poderia entrar — escolhemos decidir mais cedo",
         dias("data_compra", "pos_data_aprovacao") * 24),
        ("review_score", "order_reviews", "depois da entrega",
         "a nota é CONSEQUÊNCIA do atraso (vem depois); usar seria prever o passado", -b["pos_nota_avaliacao"]),
        ("review_comment_message / title (tem comentário?)", "order_reviews", "depois da entrega",
         "posterior + texto livre com dado pessoal", b["pos_tem_comentario"].astype(float)),
        ("review_creation_date / review_answer_timestamp", "order_reviews", "depois da entrega",
         "posterior; a pesquisa é disparada perto da data prevista", None),
        ("order_status (final)", "orders", "no fim do ciclo",
         "status final revela o desfecho (canceled/delivered); na população B é constante, por isso só define a população", None),
    ]
    linhas = []
    for col, orig, quando, motivo, s in candidatas:
        auc = np.nan
        if s is not None:
            ok = s.notna()
            a = roc_auc_score(y[ok], s[ok])
            auc = round(max(a, 1 - a), 3)
        linhas.append({"coluna": col, "origem": orig, "disponivel_quando": quando, "decisao": "REMOVIDA",
                       "motivo": motivo, "auc_univariada": auc})

    # mesmas medidas para as features permitidas (referência)
    der = DerivarFeatures().transform(b[COLUNAS_ENTRADA])
    permitidas = {"prazo_prometido_dias": der["prazo_prometido_dias"], "valor_frete": der["valor_frete"],
                  "peso_total_g": der["peso_total_g"], "valor_produtos": der["valor_produtos"],
                  "frete_sobre_valor": der["frete_sobre_valor"], "mesma_uf": der["mesma_uf"]}
    for col, s in permitidas.items():
        ok = s.notna()
        a = roc_auc_score(y[ok], s[ok])
        linhas.append({"coluna": col, "origem": "entrada da API", "disponivel_quando": "na compra", "decisao": "PERMITIDA",
                       "motivo": "conhecida no checkout", "auc_univariada": round(max(a, 1 - a), 3)})
    return pd.DataFrame(linhas)


# =========================================================================================
# 2. Pipeline
# =========================================================================================
def montar_pipeline(modelo, centroides: dict) -> Pipeline:
    """UM Pipeline do formato original até a probabilidade.

    derivar  -> features calculadas (prazo, distância, mês...)
    preparar -> ColumnTransformer:
                  numéricas:   imputação pela MEDIANA (robusta a extremos) + padronização
                               (necessária para Regressão Logística e SVM; inofensiva para árvores)
                  categóricas: imputação pela MODA + OneHotEncoder(handle_unknown="ignore")
                               (categoria nunca vista na API vira vetor de zeros em vez de erro)
    modelo   -> classificador
    Como tudo está num objeto só, o pré-processamento aprendido no treino (medianas, categorias,
    médias/desvios) é aplicado igual na API, e no CV ele é reaprendido em cada fold (sem vazamento
    de informação do fold de validação).
    """
    numericas = Pipeline([("imputar", SimpleImputer(strategy="median")), ("padronizar", StandardScaler())])
    categoricas = Pipeline([("imputar", SimpleImputer(strategy="most_frequent")),
                            ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False))])
    preparar = ColumnTransformer([("num", numericas, FEATURES_NUMERICAS), ("cat", categoricas, FEATURES_CATEGORICAS)],
                                 verbose_feature_names_out=False)
    return Pipeline([("derivar", DerivarFeatures(centroides)), ("preparar", preparar), ("modelo", modelo)])


def candidatos() -> dict:
    """Modelos vistos na disciplina. Todos (exceto o Dummy) com class_weight='balanced':
    cada positivo pesa ~12x mais no treino (1/0,08), compensando a classe minoritária.
    O GradientBoosting aparece duas vezes (com e sem balanceamento) para medir o efeito: se a
    versão sem balancear ordenar tão bem quanto (PR-AUC), preferimos ela e tratamos o
    desbalanceamento pelo LIMIAR — assim a probabilidade devolvida não fica inflada."""
    return {
        "Dummy (prior)": DummyClassifier(strategy="prior"),
        "Regressão Logística": LogisticRegression(class_weight="balanced", max_iter=3000, C=1.0),
        "SVM linear": LinearSVC(class_weight="balanced", C=0.1, max_iter=5000),
        "Árvore de Decisão": DecisionTreeClassifier(class_weight="balanced", max_depth=8, min_samples_leaf=100,
                                                    random_state=SEMENTE),
        "Random Forest": RandomForestClassifier(n_estimators=200, min_samples_leaf=20, max_features="sqrt",
                                                class_weight="balanced_subsample", n_jobs=-1, random_state=SEMENTE),
        "Gradient Boosting": HistGradientBoostingClassifier(class_weight="balanced", random_state=SEMENTE),
        "Gradient Boosting (sem balancear)": HistGradientBoostingClassifier(random_state=SEMENTE),
    }


# =========================================================================================
# 3. Comparação
# =========================================================================================
def comparar(X, y, centroides, dobras) -> pd.DataFrame:
    """(a) StratifiedKFold com cross_validate em várias métricas; (b) validação temporal.
    Na temporal, a taxa de atraso muda de um bloco para outro, então comparamos o LIFT da
    PR-AUC (PR-AUC / taxa base do bloco; 1,0 = acaso)."""
    from sklearn.metrics import average_precision_score
    skf = StratifiedKFold(n_splits=N_FOLDS, shuffle=True, random_state=SEMENTE)
    linhas = []
    for nome, modelo in candidatos().items():
        t0 = time.time()
        pipe = montar_pipeline(modelo, centroides)
        r = cross_validate(pipe, X, y, cv=skf, scoring=METRICAS_CV, n_jobs=1)
        lin = {"modelo": nome}
        for m in METRICAS_CV:
            lin[f"{m}_media"] = round(float(np.mean(r[f"test_{m}"])), 4)
            lin[f"{m}_dp"] = round(float(np.std(r[f"test_{m}"])), 4)
        lifts, rocs = [], []
        for tr, va in dobras:
            m = montar_pipeline(modelo, centroides).fit(X.iloc[tr], y[tr])
            s = escore(m, X.iloc[va])
            lifts.append(average_precision_score(y[va], s) / y[va].mean())
            rocs.append(roc_auc_score(y[va], s))
        lin["temporal_lift_pr_auc"] = round(float(np.mean(lifts)), 4)
        lin["temporal_lift_pr_auc_blocos"] = " / ".join(f"{v:.3f}" for v in lifts)
        lin["temporal_roc_auc"] = round(float(np.mean(rocs)), 4)
        lin["estratificado_lift_pr_auc"] = round(lin["pr_auc_media"] / float(y.mean()), 4)
        lin["segundos"] = round(time.time() - t0, 1)
        linhas.append(lin)
        print(f"  {nome:36s} Estratificado: PR-AUC {lin['pr_auc_media']:.4f} (lift {lin['estratificado_lift_pr_auc']:.2f}) "
              f"ROC {lin['roc_auc_media']:.3f} F2@0,5 {lin['f2_media']:.3f} | TEMPORAL: lift {lin['temporal_lift_pr_auc']:.3f} "
              f"ROC {lin['temporal_roc_auc']:.3f} | {lin['segundos']}s", flush=True)
    return pd.DataFrame(linhas)


# =========================================================================================
# 5. Busca de hiperparâmetros
# =========================================================================================
ESPACOS = {
    "Gradient Boosting": {
        "modelo__learning_rate": [0.02, 0.05, 0.1, 0.2],
        "modelo__max_iter": [100, 200, 400],
        "modelo__max_leaf_nodes": [15, 31, 63],
        "modelo__min_samples_leaf": [20, 50, 100, 200],
        "modelo__l2_regularization": [0.0, 0.1, 1.0],
        "modelo__max_features": [0.5, 0.8, 1.0],
    },
    "Random Forest": {
        "modelo__n_estimators": [200, 400],
        "modelo__min_samples_leaf": [5, 10, 20, 50],
        "modelo__max_features": ["sqrt", 0.3, 0.5],
        "modelo__max_depth": [None, 12, 20],
    },
    "Regressão Logística": {"modelo__C": [0.001, 0.003, 0.01, 0.03, 0.1, 0.3, 1, 3, 10],
                            "modelo__class_weight": [None, "balanced"]},
}
ESPACOS["Gradient Boosting (sem balancear)"] = ESPACOS["Gradient Boosting"]


def buscar(nome: str, X, y, centroides, dobras, n_iter: int = 20):
    """RandomizedSearchCV nas MESMAS dobras temporais usadas na escolha do modelo."""
    from sklearn.model_selection import ParameterGrid
    base = candidatos()[nome]
    pipe = montar_pipeline(base, centroides)
    n_iter = min(n_iter, len(ParameterGrid(ESPACOS[nome])))
    # referência: mesmo modelo com parâmetros padrão nas MESMAS dobras
    ref = cross_validate(pipe, X, y, cv=dobras, scoring="average_precision")["test_score"].mean()
    busca = RandomizedSearchCV(pipe, ESPACOS[nome], n_iter=n_iter, scoring="average_precision", cv=dobras,
                               random_state=SEMENTE, n_jobs=-1, refit=False)
    busca.fit(X, y)
    res = pd.DataFrame(busca.cv_results_)
    cols = [c for c in res.columns if c.startswith("param_")] + ["mean_test_score", "std_test_score", "rank_test_score"]
    res = res[cols].sort_values("rank_test_score")
    return busca.best_params_, float(busca.best_score_), float(ref), res


# =========================================================================================
# 6. Limiar e faixas
# =========================================================================================
def curva_limiar(y, p) -> pd.DataFrame:
    prec, rec, thr = precision_recall_curve(y, p)
    prec, rec = prec[:-1], rec[:-1]
    f2 = (1 + BETA**2) * prec * rec / np.where(BETA**2 * prec + rec == 0, 1, BETA**2 * prec + rec)
    sinalizados = np.array([(p >= t).mean() for t in thr]) if len(thr) < 5000 else None
    d = pd.DataFrame({"limiar": thr, "precisao": prec, "recall": rec, "f2": f2})
    if sinalizados is None:
        ordenado = np.sort(p)
        d["pct_sinalizados"] = 1 - np.searchsorted(ordenado, thr, side="left") / len(p)
    else:
        d["pct_sinalizados"] = sinalizados
    return d


def escolher_limiar_e_faixas(y, p) -> tuple[dict, pd.DataFrame]:
    """
    LIMIAR (classe "vai atrasar"): o ponto de MAIOR F2 nas predições da validação temporal
    (meses que o modelo não viu, dentro do treino — mais realista que o out-of-fold embaralhado).
      F2 dá ao recall 4x o peso da precisão: deixar passar um atraso (falso negativo) custa mais
      — cliente insatisfeito, contato reativo, avaliação ruim — do que um contato/conferência
      desnecessária (falso positivo), que custa alguns minutos de um operador.
    FAIXAS:
      baixo  : prob < limiar                   -> fluxo normal
      médio  : limiar <= prob < corte_alto     -> monitorar (logística confere postagem)
      alto   : prob >= corte_alto              -> agir: contato proativo / priorizar envio
      corte_alto = percentil 90 das probabilidades na validação temporal: a faixa alta reúne os
      10% de pedidos de maior risco. Critério de CAPACIDADE: o contato proativo é a ação mais cara
      (tempo do atendimento + risco de alarmar o cliente), e ~1 em cada 10 pedidos é um volume que
      a equipe consegue contatar. A precisão e o lift dessa faixa são reportados para mostrar que
      ela concentra atrasos. (Tentamos antes um critério de precisão = 2x/4x a taxa base: com 2x a
      faixa média ficava vazia; com 4x o corte era inatingível em meses de taxa alta.)
    """
    curva = curva_limiar(y, p)
    i = int(curva["f2"].idxmax())
    limiar = float(curva.loc[i, "limiar"])
    base = float(np.mean(y))
    corte_alto = float(np.quantile(p, 1 - CAPACIDADE_ALTO))
    if corte_alto <= limiar:  # garante que a faixa média exista
        raise ValueError(f"corte alto {corte_alto:.3f} <= limiar {limiar:.3f}: revisar critério das faixas")

    def resumo(t):
        sel = p >= t
        return {"precisao": float(y[sel].mean()) if sel.any() else 0.0, "recall": float(y[sel].sum() / y.sum()),
                "pct_pedidos": float(sel.mean())}

    faixas = {
        "limiar": round(limiar, 4),
        "corte_alto": round(corte_alto, 4),
        "criterio_limiar": f"máximo F{BETA} nas predições da validação temporal (meses não vistos do treino)",
        "criterio_corte_alto": f"percentil {int(100 * (1 - CAPACIDADE_ALTO))} das probabilidades na validação temporal (faixa alta = {int(100 * CAPACIDADE_ALTO)}% de maior risco, capacidade de contato)",
        "taxa_base_validacao": round(base, 4),
        "validacao_no_limiar": {k: round(v, 4) for k, v in resumo(limiar).items()},
        "validacao_no_corte_alto": {k: round(v, 4) for k, v in resumo(corte_alto).items()},
        "faixas": [
            {"faixa": "baixo", "de": 0.0, "ate": round(limiar, 4),
             "mensagem": "Baixo risco de atraso: seguir o fluxo normal."},
            {"faixa": "medio", "de": round(limiar, 4), "ate": round(corte_alto, 4),
             "mensagem": "Risco médio de atraso: acompanhar a postagem e o rastreio."},
            {"faixa": "alto", "de": round(corte_alto, 4), "ate": 1.0,
             "mensagem": "Alto risco de atraso: considere priorizar o envio e avisar o cliente proativamente."},
        ],
    }
    return faixas, curva


def faixa_de(p: float, faixas: dict) -> str:
    if p >= faixas["corte_alto"]:
        return "alto"
    if p >= faixas["limiar"]:
        return "medio"
    return "baixo"


# =========================================================================================
# 7. Artefatos
# =========================================================================================
def input_schema(treino: pd.DataFrame) -> dict:
    import quality_rules as Q
    L = C.LIMITES
    cats = Q.categorias_validas()
    return {
        "titulo": "Pedido no momento da compra (formato original)",
        "versao_modelo": VERSAO_MODELO,
        "observacao": "Mesmas regras de ml/quality_rules.py (na_api=True) e do AnaliseRequest no back-end.",
        "campos": {
            "data_compra": {"tipo": "datetime", "obrigatorio": True, "formato": "YYYY-MM-DDTHH:MM:SS",
                            "regras": ["não pode estar no futuro (TEM-02)"]},
            "data_estimada_entrega": {"tipo": "date", "obrigatorio": True, "formato": "YYYY-MM-DD",
                                      "regras": ["posterior à data da compra (CON-01)",
                                                 f"prazo entre {L['prazo_prometido_min_dias']} e {L['prazo_prometido_max_dias']} dias (CON-02)"]},
            "uf_cliente": {"tipo": "string", "obrigatorio": True, "valores": C.UFS_VALIDAS},
            "uf_vendedor": {"tipo": "string", "obrigatorio": True, "valores": C.UFS_VALIDAS},
            "categoria_principal": {"tipo": "string", "obrigatorio": True, "valores": cats},
            "qtd_itens": {"tipo": "integer", "obrigatorio": True, "min": L["qtd_itens_min"], "max": L["qtd_itens_max"]},
            "qtd_vendedores": {"tipo": "integer", "obrigatorio": True, "min": 1, "max": L["qtd_itens_max"],
                               "regras": ["<= qtd_itens (CON-03)"]},
            "valor_produtos": {"tipo": "number", "obrigatorio": True, "min_exclusivo": 0, "max": L["valor_produtos_max"]},
            "valor_frete": {"tipo": "number", "obrigatorio": True, "min": 0, "max": L["valor_frete_max"]},
            "peso_total_g": {"tipo": "number", "obrigatorio": True, "min_exclusivo": 0, "max": L["peso_total_max_g"]},
            "volume_total_cm3": {"tipo": "number", "obrigatorio": True, "min_exclusivo": 0, "max": L["volume_total_max_cm3"]},
            "tipo_pagamento": {"tipo": "string", "obrigatorio": True, "valores": C.TIPOS_PAGAMENTO_VALIDOS},
            "parcelas": {"tipo": "integer", "obrigatorio": True, "min": L["parcelas_min"], "max": L["parcelas_max"],
                         "regras": ["> 1 somente se tipo_pagamento = credit_card (CON-04)"]},
        },
        "exemplo": json.loads(treino[COLUNAS_ENTRADA].iloc[[0]].assign(
            data_compra=lambda d: d["data_compra"].dt.strftime("%Y-%m-%dT%H:%M:%S"),
            data_estimada_entrega=lambda d: d["data_estimada_entrega"].dt.strftime("%Y-%m-%d"),
        ).astype(object).to_json(orient="records", force_ascii=False))[0],
    }


def main() -> None:
    C.REPORTS.mkdir(parents=True, exist_ok=True)
    C.MODEL_DIR.mkdir(parents=True, exist_ok=True)
    df, cent = carregar()
    treino, teste = dividir(df)
    X, y = xy(treino)
    print(f"Treino: {len(treino)} pedidos ({100 * y.mean():.2f}% atrasados) | teste reservado: {len(teste)}")

    print("\n[1] Vazamento")
    vaz = tabela_vazamento()
    vaz.to_csv(C.REPORTS / "vazamento.csv", index=False)
    print(vaz[["coluna", "decisao", "auc_univariada"]].to_string(index=False))

    dobras = blocos_temporais(treino)
    print(f"\n[3] Comparação: {N_FOLDS}-fold estratificado + validação temporal {BLOCOS_TEMPORAIS}")
    comp = comparar(X, y, cent, dobras)
    comp.to_csv(C.REPORTS / "comparacao_modelos.csv", index=False)

    # Critério: maior LIFT de PR-AUC na validação temporal (prever meses futuros é o uso real).
    elegiveis = comp[comp["modelo"].isin(ESPACOS)]
    melhor = elegiveis.sort_values("temporal_lift_pr_auc", ascending=False).iloc[0]["modelo"]
    print(f"\n[5] Melhor família na validação temporal: {melhor}. RandomizedSearchCV (dobras temporais)...")
    params, score, ref, res = buscar(melhor, X, y, cent, dobras)
    res.to_csv(C.REPORTS / "busca_hiperparametros.csv", index=False)
    print(f"  PR-AUC média nas dobras temporais: padrão {ref:.4f} -> melhor {score:.4f} (ganho {score - ref:+.4f})\n  {params}")

    final = montar_pipeline(candidatos()[melhor], cent).set_params(**params)

    print("\n[6] Limiar e faixas (predições da validação temporal)")
    y_val, p_val, bloco = predizer_temporal(final, X, y, dobras)
    faixas, curva = escolher_limiar_e_faixas(y_val, p_val)
    curva.to_csv(C.REPORTS / "limiar_curva.csv", index=False)
    pd.DataFrame({"y": y_val, "p_val": p_val, "bloco": bloco}).to_parquet(C.DATA_PROCESSED / "validacao_temporal_pred.parquet", index=False)
    print(json.dumps({k: faixas[k] for k in ["limiar", "corte_alto", "validacao_no_limiar", "validacao_no_corte_alto"]}, indent=1))

    print("\n[7] Treino final em todo o treino e artefatos")
    final.fit(X, y)
    Xd = final.named_steps["derivar"].transform(X)
    metadata = {
        "versao_modelo": VERSAO_MODELO,
        "variante": "B — atraso na entrega (entregue em dia posterior à data prometida)",
        "data_treino": datetime.now().isoformat(timespec="seconds"),
        "algoritmo": f"{melhor} ({type(final.named_steps['modelo']).__name__})",
        "hiperparametros": {k.replace("modelo__", ""): v for k, v in params.items()},
        "versao_dados": C.VERSAO_DADOS,
        "sha256_dados_treino": json.loads((C.REPORTS / "linhagem_dados.json").read_text(encoding="utf-8"))["saidas"]["pedidos_tratados.parquet"]["sha256"],
        "periodo_treino": [str(treino["data_compra"].min().date()), str(treino["data_compra"].max().date())],
        "periodo_teste": [str(teste["data_compra"].min().date()), str(teste["data_compra"].max().date())],
        "n_treino": int(len(treino)), "n_teste": int(len(teste)),
        "taxa_atraso_treino": round(float(y.mean()), 4),
        "features_entrada": COLUNAS_ENTRADA,
        "features_modelo": {"numericas": FEATURES_NUMERICAS, "categoricas": FEATURES_CATEGORICAS},
        "metrica_principal": "PR-AUC (average precision)",
        "metrica_operacional": f"F{BETA} no limiar",
        "criterio_escolha_modelo": "maior lift de PR-AUC na validação temporal (walk-forward) dentro do treino",
        "blocos_validacao_temporal": BLOCOS_TEMPORAIS,
        "features_fora_do_modelo": FEATURES_FORA_DO_MODELO,
        "metricas_cv_treino": comp.set_index("modelo").loc[melhor, [c for c in comp.columns if c.endswith("_media")]].to_dict(),
        "metricas_validacao_temporal": comp.set_index("modelo").loc[melhor, ["temporal_lift_pr_auc", "temporal_roc_auc"]].to_dict(),
        "busca_hiperparametros": {"pr_auc_padrao": round(ref, 4), "pr_auc_melhor": round(score, 4),
                                  "dobras": "validação temporal", "combinacoes_testadas": int(len(res))},
        "calibracao_validacao": {"prob_media_prevista": round(float(p_val.mean()), 4), "taxa_real": round(float(y_val.mean()), 4)},
        "class_weight": str(getattr(final.named_steps["modelo"], "class_weight", None)),
        **faixas,
        "baseline_explicacao": E.calcular_baseline(Xd),
        "metodo_explicacao": "contribuição por substituição do grupo de features pelo valor típico do treino (ml/explicacao.py)",
        "versoes_bibliotecas": {"python": sys.version.split()[0], "scikit-learn": sklearn.__version__,
                                "pandas": pd.__version__, "numpy": np.__version__, "joblib": joblib.__version__},
        "metricas_teste": None,  # preenchido pelo evaluate.py
    }
    joblib.dump(final, C.MODEL_DIR / "model.joblib", compress=3)
    (C.MODEL_DIR / "metadata.json").write_text(json.dumps(metadata, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    (C.MODEL_DIR / "input_schema.json").write_text(json.dumps(input_schema(treino), indent=2, ensure_ascii=False), encoding="utf-8")
    print("Artefatos em", C.MODEL_DIR)


if __name__ == "__main__":
    main()
