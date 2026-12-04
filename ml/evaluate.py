"""Fase 2 — Avaliação FINAL no conjunto de teste (abr–ago/2018), explicabilidade e model card.

Uso:  python ml/evaluate.py      (depois de train.py)

É o ÚNICO lugar em que o teste é usado. Nada aqui muda o modelo, o limiar ou as faixas:
eles foram escolhidos no treino. Saídas:
  reports/metricas_teste.json, reports/faixas_teste.csv, reports/importancia_permutacao.csv,
  reports/desempenho_mensal_teste.csv, reports/analise_erros.csv, reports/exemplos_explicacao.json, reports/figuras/modelo_*.png
  model-service/artifacts/metadata.json (campo metricas_teste)
  docs/model_card.md (gerado a partir dos números)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.inspection import permutation_importance
from sklearn.metrics import (accuracy_score, average_precision_score, balanced_accuracy_score, brier_score_loss,
                             confusion_matrix, fbeta_score, precision_recall_curve, precision_score, recall_score,
                             roc_auc_score)

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C  # noqa: E402
import explicacao as E  # noqa: E402
import graficos as G  # noqa: E402
from train import BETA, carregar, dividir, faixa_de, xy  # noqa: E402

# Lift mensal mínimo para manter o modelo em uso: um pouco abaixo do pior bloco da validação temporal (treino).
LIFT_MINIMO = 1.4

NOMES_ENTRADA = {
    "data_compra": "data da compra (entra no prazo prometido)", "data_estimada_entrega": "data prometida (entra no prazo prometido)",
    "uf_cliente": "UF do cliente", "uf_vendedor": "UF do vendedor", "categoria_principal": "categoria",
    "qtd_itens": "nº de itens", "qtd_vendedores": "nº de vendedores", "valor_produtos": "valor dos produtos",
    "valor_frete": "valor do frete", "peso_total_g": "peso total", "volume_total_cm3": "volume total",
    "tipo_pagamento": "meio de pagamento", "parcelas": "parcelas",
}


def metricas(y, p, limiar) -> dict:
    yhat = (p >= limiar).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, yhat).ravel()
    return {
        "pr_auc": average_precision_score(y, p), "roc_auc": roc_auc_score(y, p),
        f"f{BETA}": fbeta_score(y, yhat, beta=BETA, zero_division=0), "recall": recall_score(y, yhat),
        "precisao": precision_score(y, yhat, zero_division=0), "acuracia": accuracy_score(y, yhat),
        "acuracia_balanceada": balanced_accuracy_score(y, yhat), "brier": brier_score_loss(y, p),
        "pct_sinalizados": float(yhat.mean()), "taxa_base": float(np.mean(y)),
        "vp": int(tp), "fp": int(fp), "fn": int(fn), "vn": int(tn),
    }


def por_grupo(df: pd.DataFrame, col: str, limiar: float, min_n: int = 300) -> pd.DataFrame:
    linhas = []
    for g, d in df.groupby(col, observed=True):
        if len(d) < min_n:
            continue
        y, yhat = d["y"].to_numpy(), (d["p"] >= limiar).astype(int).to_numpy()
        pos, neg = y.sum(), (1 - y).sum()
        linhas.append({"dimensao": col, "grupo": str(g), "n": len(d), "taxa_atraso": y.mean(),
                       "recall": (yhat[y == 1].mean() if pos else np.nan),
                       "precisao": (y[yhat == 1].mean() if yhat.sum() else np.nan),
                       "taxa_falso_positivo": (yhat[y == 0].mean() if neg else np.nan),
                       "pr_auc": (average_precision_score(y, d["p"]) if 0 < pos < len(d) else np.nan)})
    return pd.DataFrame(linhas)


def main() -> None:
    meta_path = C.MODEL_DIR / "metadata.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    modelo = joblib.load(C.MODEL_DIR / "model.joblib")
    df, _ = carregar()
    treino, teste = dividir(df)
    X, y = xy(teste)
    p = modelo.predict_proba(X)[:, 1]
    lim, alto = meta["limiar"], meta["corte_alto"]
    G.aplicar_estilo()

    # ------------------------------------------------------------------ métricas
    m_modelo = metricas(y, p, lim)
    p_dummy = np.full(len(y), float(treino[C.ALVO].mean()))  # Dummy(prior): prevê sempre a taxa do treino
    m_dummy = metricas(y, p_dummy, lim)
    m_dummy["pr_auc"] = float(np.mean(y))  # AP de um classificador constante = taxa base
    res = {"modelo": {k: round(v, 4) if isinstance(v, float) else v for k, v in m_modelo.items()},
           "dummy_prior": {k: round(v, 4) if isinstance(v, float) else v for k, v in m_dummy.items()},
           "n_teste": int(len(y)), "periodo_teste": meta["periodo_teste"]}
    (C.REPORTS / "metricas_teste.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(res, indent=1, ensure_ascii=False))

    # ------------------------------------------------------------------ faixas no teste
    tf = pd.DataFrame({"y": y, "p": p})
    tf["faixa"] = [faixa_de(v, meta) for v in p]
    fx = tf.groupby("faixa").agg(pedidos=("y", "size"), atrasados=("y", "sum"), taxa_real=("y", "mean"),
                                 prob_media=("p", "mean")).reindex(["baixo", "medio", "alto"])
    fx["pct_pedidos"] = fx["pedidos"] / len(tf)
    fx["pct_dos_atrasos"] = fx["atrasados"] / tf["y"].sum()
    fx["lift"] = fx["taxa_real"] / tf["y"].mean()
    fx.round(4).to_csv(C.REPORTS / "faixas_teste.csv")
    print(fx.round(3).to_string())

    # ------------------------------------------------------------------ desempenho mês a mês
    # O lift (PR-AUC / taxa base do mês) mostra se o modelo AINDA ordena o risco em cada mês.
    tf["mes"] = teste["data_compra"].dt.to_period("M").astype(str).to_numpy()
    tf["prazo"] = ((pd.to_datetime(teste["data_estimada_entrega"]) - teste["data_compra"]).dt.total_seconds() / 86400).to_numpy()
    mensal = pd.DataFrame([{"mes": mes, "pedidos": len(g), "taxa_atraso": g["y"].mean(),
                            "lift_pr_auc": average_precision_score(g["y"], g["p"]) / g["y"].mean(),
                            "pct_faixa_alta": (g["p"] >= alto).mean(), "prazo_mediano_dias": g["prazo"].median()}
                           for mes, g in tf.groupby("mes")])
    mensal.round(4).to_csv(C.REPORTS / "desempenho_mensal_teste.csv", index=False)
    print(mensal.round(3).to_string(index=False))

    # ------------------------------------------------------------------ curva PR
    oof = pd.read_parquet(C.DATA_PROCESSED / "validacao_temporal_pred.parquet")
    fig, ax = plt.subplots(figsize=(7.5, 5))
    for yy, pp, cor, nome in [(oof["y"], oof["p_val"], G.CINZA, "validação temporal (treino)"), (y, p, G.AZUL, "teste")]:
        pr, rc, _ = precision_recall_curve(yy, pp)
        ax.plot(rc, pr, color=cor, label=f"{nome}  PR-AUC {average_precision_score(yy, pp):.3f}")
    for t, rot in [(lim, "limiar"), (alto, "corte alto")]:
        yh = p >= t
        ax.plot(recall_score(y, yh), precision_score(y, yh, zero_division=0), "o", color=G.LARANJA, ms=8)
        ax.annotate(f"{rot} ({t:.2f})", (recall_score(y, yh), precision_score(y, yh, zero_division=0)),
                    xytext=(8, 6), textcoords="offset points", color=G.TEXTO_2, fontsize=9)
    ax.axhline(np.mean(y), color=G.CINZA, ls="--", lw=1)
    ax.text(0.99, np.mean(y), f"Dummy = taxa base do teste ({100 * np.mean(y):.1f}%)", ha="right", va="bottom",
            color=G.TEXTO_2, fontsize=8)
    ax.set_xlabel("recall (atrasos encontrados)"); ax.set_ylabel("precisão (sinalizados que atrasam)")
    ax.set_title("Curva precisão × recall"); ax.legend(loc="upper right"); ax.set_ylim(0, 1)
    G.salvar(fig, "modelo_curva_pr"); plt.close(fig)

    # ------------------------------------------------------------------ permutation importance (global)
    print("Permutation importance (teste, PR-AUC, 5 repetições)...")
    pi = permutation_importance(modelo, X, y, scoring="average_precision", n_repeats=5, random_state=42, n_jobs=-1)
    imp = pd.DataFrame({"campo": X.columns, "descricao": [NOMES_ENTRADA[c] for c in X.columns],
                        "queda_pr_auc_media": pi.importances_mean, "queda_pr_auc_dp": pi.importances_std}
                       ).sort_values("queda_pr_auc_media", ascending=False)
    imp.round(5).to_csv(C.REPORTS / "importancia_permutacao.csv", index=False)
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.barh(imp["descricao"], imp["queda_pr_auc_media"], xerr=imp["queda_pr_auc_dp"], color=G.AZUL, height=0.6,
            error_kw={"ecolor": G.CINZA, "lw": 1})
    ax.invert_yaxis(); ax.grid(axis="y", visible=False)
    ax.set_xlabel("queda na PR-AUC do teste quando o campo é embaralhado"); ax.set_title("Importância global (permutation importance)")
    G.salvar(fig, "modelo_importancia_permutacao"); plt.close(fig)

    # ------------------------------------------------------------------ análise de erros
    d = meta  # alias
    der = modelo.named_steps["derivar"].transform(X)
    ea = pd.DataFrame({"y": y, "p": p, "regiao_cliente": der["regiao_cliente"], "uf_cliente": der["uf_cliente"],
                       "mes_compra": teste["data_compra"].dt.to_period("M").astype(str),
                       "categoria_principal": der["categoria_principal"], "tipo_pagamento": der["tipo_pagamento"],
                       "mesma_uf": der["mesma_uf"].map({1.0: "mesma UF", 0.0: "UFs diferentes"}),
                       "faixa_prazo": pd.cut(der["prazo_prometido_dias"], [0, 15, 25, 35, 200],
                                             labels=["até 15 dias", "15–25", "25–35", "mais de 35"])})
    erros = pd.concat([por_grupo(ea, c, lim) for c in ["regiao_cliente", "mes_compra", "mesma_uf", "faixa_prazo", "tipo_pagamento", "categoria_principal"]])
    erros.round(4).to_csv(C.REPORTS / "analise_erros.csv", index=False)

    yhat = p >= lim
    perfil = pd.DataFrame({
        "verdadeiro positivo": der[(y == 1) & yhat].describe().loc["50%"],
        "falso negativo": der[(y == 1) & ~yhat].describe().loc["50%"],
        "falso positivo": der[(y == 0) & yhat].describe().loc["50%"],
        "verdadeiro negativo": der[(y == 0) & ~yhat].describe().loc["50%"],
    }).loc[["prazo_prometido_dias", "distancia_uf_km", "valor_produtos", "valor_frete", "peso_total_g", "mesma_uf"]]
    perfil.round(2).to_csv(C.REPORTS / "perfil_erros_mediana.csv")

    # ------------------------------------------------------------------ explicações locais de exemplo
    exemplos = []
    for faixa in ["alto", "medio", "baixo"]:
        idx = int(np.where(tf["faixa"].to_numpy() == faixa)[0][0])
        linha = X.iloc[[idx]]
        fat = E.principais_fatores(modelo, linha, meta["baseline_explicacao"], top=3)[0]
        exemplos.append({"faixa": faixa, "probabilidade": round(float(p[idx]), 4), "atrasou_de_fato": bool(y[idx]),
                         "entrada": json.loads(linha.assign(data_compra=linha["data_compra"].astype(str),
                                                            data_estimada_entrega=linha["data_estimada_entrega"].astype(str))
                                               .astype(object).to_json(orient="records", force_ascii=False))[0],
                         "principais_fatores": fat})
    (C.REPORTS / "exemplos_explicacao.json").write_text(json.dumps(exemplos, indent=2, ensure_ascii=False), encoding="utf-8")

    # ------------------------------------------------------------------ metadata + model card
    meta["metricas_teste"] = res["modelo"]
    meta["metricas_teste_dummy"] = res["dummy_prior"]
    meta["faixas_teste"] = json.loads(fx.round(4).reset_index().to_json(orient="records"))
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    escrever_model_card(meta, res, fx, imp, erros, mensal, oof)
    print("ok — model card em docs/model_card.md")


def _pct(v, casas=1):
    return f"{100 * v:.{casas}f}%".replace(".", ",")


def _n(v, casas=3):
    return f"{v:.{casas}f}".replace(".", ",")


def escrever_model_card(meta, res, fx, imp, erros, mensal, oof) -> None:
    m, dm = res["modelo"], res["dummy_prior"]
    comp = pd.read_csv(C.REPORTS / "comparacao_modelos.csv")
    linhas_comp = "\n".join(
        f"| {r.modelo} | {_n(r.pr_auc_media)} ± {_n(r.pr_auc_dp)} | {_n(r.roc_auc_media)} | {_n(r.f2_media)} | "
        f"{_n(r.recall_media)} | {_n(r.acuracia_media)} | **{_n(r.temporal_lift_pr_auc, 2)}** | {_n(r.temporal_roc_auc)} |"
        for r in comp.itertuples())
    v0 = json.loads((C.REPORTS / "metricas_teste_v0_com_mes.json").read_text(encoding="utf-8"))["modelo"]
    vt = pd.read_csv(C.REPORTS / "validacao_temporal.csv")
    vt_res = vt.assign(tipo=vt.validacao.str.startswith("temporal")).groupby(["modelo", "features", "tipo"])["lift_pr_auc"].mean()
    gbv = "Gradient Boosting (sem balancear)"
    v0_cv = pd.read_csv(C.REPORTS / "comparacao_modelos_v0_com_mes.csv").set_index("modelo").loc[gbv, "pr_auc_media"]
    linhas_fx = "\n".join(
        f"| {f} | {_pct(r.pct_pedidos)} | {_pct(r.taxa_real)} | {_n(r.lift, 2)}x | {_pct(r.pct_dos_atrasos)} |"
        for f, r in fx.iterrows())
    top_imp = "\n".join(f"| {r.descricao} | {_n(r.queda_pr_auc_media, 4)} |" for r in imp.head(6).itertuples())
    reg = erros[erros["dimensao"] == "regiao_cliente"].sort_values("taxa_atraso", ascending=False)
    linhas_reg = "\n".join(f"| {r.grupo} | {r.n} | {_pct(r.taxa_atraso)} | {_pct(r.recall)} | {_pct(r.taxa_falso_positivo)} |"
                           for r in reg.itertuples())
    linhas_mes = "\n".join(
        f"| {r.mes} | {r.pedidos} | {_pct(r.taxa_atraso)} | {_n(r.lift_pr_auc, 2)} | {_pct(r.pct_faixa_alta)} | {_n(r.prazo_mediano_dias, 1)} |"
        for r in mensal.itertuples())
    pior_mes = mensal.sort_values("lift_pr_auc").iloc[0]
    if pior_mes.lift_pr_auc <= 1:
        texto_pior = "nele o modelo **não ordenou** o risco melhor que o acaso"
    else:
        texto_pior = "ainda acima do acaso"
    pior_bloco = min(average_precision_score(g["y"], g["p_val"]) / g["y"].mean() for _, g in oof.groupby("bloco"))
    abaixo = mensal[mensal["lift_pr_auc"] < LIFT_MINIMO]["mes"].tolist()
    texto_alerta = ("o alerta teria disparado no teste em: **" + ", ".join(abaixo) + "**. Antes de um uso real, o modelo\n  precisaria "
                    "ser retreinado com dados mais recentes" if abaixo else "nenhum mês do teste dispararia o alerta")
    b = meta["busca_hiperparametros"]
    gb = comp.set_index("modelo")
    gb_bal, gb_sem = gb.loc["Gradient Boosting"], gb.loc["Gradient Boosting (sem balancear)"]
    cal = meta["calibracao_validacao"]
    if meta["class_weight"] in ("None", "none", ""):
        texto_desbal = (
            f"o Gradient Boosting com `class_weight=\"balanced\"` teve PR-AUC {_n(gb_bal.pr_auc_media, 4)} e, **sem**, "
            f"{_n(gb_sem.pr_auc_media, 4)}: balancear **não melhorou a ordenação**. Sem balancear, no limiar padrão de 0,5 o modelo "
            f"quase não prevê atraso (recall {_n(gb_sem.recall_media)}), mas isso é só o limiar estar no lugar errado. "
            "Escolhemos o modelo **sem** `class_weight` e tratamos o desbalanceamento **movendo o limiar** (seção 6). Vantagem: "
            "a probabilidade devolvida pela API continua na escala real (seção 6).")
        texto_calib = (
            f"Sem `class_weight`, a probabilidade fica na escala real: na validação, a média prevista foi {_pct(cal['prob_media_prevista'], 2)} "
            f"contra {_pct(cal['taxa_real'], 2)} de atrasos reais. No teste, onde a taxa caiu, o modelo tende a **superestimar** "
            "(ver Brier e as faixas na seção 7). A interface mostra a **faixa** como informação principal.")
    else:
        texto_desbal = (
            f"o mesmo Gradient Boosting foi treinado com e sem `class_weight=\"balanced\"`. Na validação temporal (critério), "
            f"o balanceado teve lift {_n(gb_bal.temporal_lift_pr_auc, 3)} contra {_n(gb_sem.temporal_lift_pr_auc, 3)}; sem balancear, no limiar de 0,5, "
            f"o modelo quase não prevê atraso (recall {_n(gb_sem.recall_media)}). Usamos **duas técnicas**: `class_weight=\"balanced\"` "
            "(cada atraso pesa ~12× na perda, sem descartar nem inventar dados, ao contrário de undersampling e SMOTE) e o "
            "**ajuste do limiar** pelo custo (seção 6).")
        texto_calib = (
            f"O `class_weight=\"balanced\"` **infla** a escala: na validação, a média prevista foi {_pct(cal['prob_media_prevista'], 2)} "
            f"contra {_pct(cal['taxa_real'], 2)} de atrasos reais. Por isso o número é um **escore de risco** para ordenar pedidos, "
            "não a chance real de atraso. A interface mostra a **faixa** como informação principal e chama o número de \"escore\".")
    texto = f"""# Model Card — Risco de atraso na entrega (Olist, Variante B)

> Gerado por `ml/evaluate.py` a partir das métricas calculadas. Não edite à mão: rode
> `python ml/train.py && python ml/evaluate.py`.

| Campo | Valor |
|---|---|
| Versão do modelo | **{meta['versao_modelo']}** |
| Data do treino | {meta['data_treino']} |
| Algoritmo | {meta['algoritmo']} dentro de um Pipeline scikit-learn (derivação de features → ColumnTransformer → classificador) |
| Versão dos dados | {meta['versao_dados']} (SHA-256 `{meta['sha256_dados_treino'][:16]}…`) |
| Artefatos | `model-service/artifacts/model.joblib`, `metadata.json`, `input_schema.json` |
| Responsáveis | Frazão (modelagem), Italo (dados) — ver README |

## 1. Finalidade
Calcular, **no momento da compra**, um escore de risco (ordenação) de o pedido ser entregue **em dia posterior à data
prometida ao cliente**, e traduzi-lo em uma faixa de risco (baixo, médio, alto) para que a **logística**
priorize o envio e o **atendimento** avise o cliente antes de ele reclamar.

É **apoio à decisão**: um humano decide o que fazer. Qualquer predição pode ser revista por um gestor
(LGPD art. 20).

## 2. Usos indevidos (não use para)
- avaliar, punir ou negar atendimento a **clientes** (o risco é do *pedido/rota*, não da pessoa);
- descredenciar ou penalizar **vendedores** sem análise humana;
- alterar preço ou frete cobrado do cliente;
- prever pedidos **fora do domínio**: outras plataformas, períodos muito diferentes (greve geral, pandemia), pedidos internacionais;
- uso comercial (a licença da base é CC BY-NC-SA 4.0).

## 3. Dados
- **Fonte:** Brazilian E-Commerce Public Dataset by Olist (Kaggle, CC BY-NC-SA 4.0).
- **População:** pedidos **entregues**, compras de {C.INICIO_JANELA[:10]} a {C.FIM_JANELA[:10]}.
- **Treino:** {meta['periodo_treino'][0]} a {meta['periodo_treino'][1]}, {meta['n_treino']} pedidos, {_pct(meta['taxa_atraso_treino'], 2)} atrasados.
- **Teste:** {meta['periodo_teste'][0]} a {meta['periodo_teste'][1]}, {meta['n_teste']} pedidos, {_pct(m['taxa_base'], 2)} atrasados.
  A divisão é **temporal**: o modelo é avaliado em meses que ele nunca viu, como no uso real.
- **Entradas (13, disponíveis na compra):** {', '.join(meta['features_entrada'])}.
- **Derivadas no Pipeline e usadas:** prazo prometido (dias), mesma UF, região do cliente e do vendedor, distância entre
  UFs, frete/valor. **Mês e dia da semana** são calculados mas ficam **fora do modelo** (seção 5).
- **Removidas por vazamento:** datas reais de entrega e de envio, aprovação, limite de postagem, status final e tudo
  de avaliações (`reports/vazamento.csv` traz a AUC que cada uma teria sozinha).
- **Removidas por privacidade:** CEP, cidade, lat/long, IDs (pseudonimizados e fora do modelo), comentários.

## 4. Qual erro custa mais e a métrica escolhida
| Erro | O que acontece | Custo |
|---|---|---|
| **Falso negativo** (atrasou, o modelo disse "baixo") | ninguém age; o cliente descobre o atraso sozinho, reclama, avalia mal | **alto** |
| Falso positivo (não atrasou, o modelo sinalizou) | um operador confere a postagem ou manda um aviso desnecessário | baixo |

- **Métrica principal: PR-AUC** (average precision). Mede a qualidade da *ordenação* de risco sem depender
  de limiar e é sensível à classe positiva rara (~7%). A ROC-AUC fica otimista com classes desbalanceadas, e a
  acurácia não serve: o Dummy acerta {_pct(dm['acuracia'])} no teste dizendo sempre "no prazo".
- **Métrica operacional: F2** no limiar: o recall pesa 4× a precisão, pela tabela de custos acima.

## 5. Comparação de modelos e validação
Duas validações, as duas **só no treino**:
- **StratifiedKFold** (5 dobras, `cross_validate` em várias métricas), pedido pela disciplina. F2, recall e acurácia usam o limiar padrão de 0,5.
- **Validação temporal (walk-forward)**: treina com o passado e valida no trimestre seguinte (out–dez/2017 e jan–mar/2018).
  Como a taxa de atraso muda entre trimestres, comparamos o **lift da PR-AUC** (PR-AUC ÷ taxa base; 1,0 = acaso).
  **É o critério de escolha**, porque o uso real é prever meses futuros.

| Modelo | PR-AUC estratif. (média ± dp) | ROC-AUC estratif. | F2@0,5 | Recall@0,5 | Acurácia@0,5 | **Lift PR-AUC temporal** | ROC-AUC temporal |
|---|---|---|---|---|---|---|---|
{linhas_comp}

- Todos os modelos superam o **Dummy** (lift 1,0).
- Escolhido: **{meta['algoritmo']}**, o de maior lift temporal. Gradient Boosting, Random Forest e Regressão Logística ficam
  próximos na validação temporal: o limite está na **informação disponível na compra**, não no algoritmo. O SVM linear não
  entra na escolha porque não tem `predict_proba`, de onde sai o escore de risco (ordenação) exigido pela API.

### 5.1 A lição do primeiro teste: por que a validação temporal virou o critério
Na primeira versão, o modelo usava **mês** e **dia da semana** da compra e foi escolhido só pelo StratifiedKFold (PR-AUC {_n(v0_cv)} no CV).
No teste, a PR-AUC caiu para **{_n(v0['pr_auc'])}** (ROC-AUC {_n(v0['roc_auc'])}). Para entender a queda **sem usar o teste para
escolher nada**, rodamos `ml/validacao_temporal.py` **dentro do treino**:

| Conjunto de features | Lift PR-AUC no StratifiedKFold | Lift PR-AUC na validação temporal |
|---|---|---|
| todas (com mês e dia) | {_n(vt_res[(gbv, 'todas as features', False)], 2)} | {_n(vt_res[(gbv, 'todas as features', True)], 2)} |
| sem mês | {_n(vt_res[(gbv, 'sem mês da compra', False)], 2)} | {_n(vt_res[(gbv, 'sem mês da compra', True)], 2)} |
| **sem mês e sem dia da semana** | {_n(vt_res[(gbv, 'sem mês e sem dia da semana', False)], 2)} | **{_n(vt_res[(gbv, 'sem mês e sem dia da semana', True)], 2)}** |

(Gradient Boosting sem balancear; a Regressão Logística mostra o mesmo padrão em `reports/validacao_temporal.csv`.)

**Diagnóstico:** o StratifiedKFold embaralha meses entre as dobras, então o "mês" deixava o modelo **decorar eventos de
meses específicos** (ex.: o pico de fev–mar/2018). Isso parece ótimo na validação embaralhada e **piora** a previsão de meses
futuros. **Decisões:** (1) remover mês e dia da semana do modelo, o que também reduz quase-identificadores;
(2) escolher modelo e hiperparâmetros pela validação temporal.

**Resultado, sem exagero:** no teste, a versão final tem PR-AUC {_n(m['pr_auc'])} contra {_n(v0['pr_auc'])} da primeira versão (praticamente
igual) e ROC-AUC {_n(m['roc_auc'])} contra {_n(v0['roc_auc'])}. O ganho principal **não** é de desempenho, e sim de **honestidade da estimativa**:
a validação temporal previu lift ≈ {_n(meta['metricas_validacao_temporal']['temporal_lift_pr_auc'], 2)} e o teste deu {_n(m['pr_auc'] / m['taxa_base'], 2)}, enquanto a validação embaralhada
prometia ≈ 3,5. Além disso, o modelo ficou mais simples e usa menos quase-identificadores. O resultado do primeiro teste está em
`reports/metricas_teste_v0_com_mes.json`, por transparência.
- **Desbalanceamento:** {texto_desbal}
- **Busca de hiperparâmetros** (RandomizedSearchCV, {b['combinacoes_testadas']} combinações, nas dobras temporais): PR-AUC média de {_n(b['pr_auc_padrao'], 4)}
  (padrão) para {_n(b['pr_auc_melhor'], 4)} (ganho de {_n(b['pr_auc_melhor'] - b['pr_auc_padrao'], 4)}). Melhores parâmetros:
  `{meta['hiperparametros']}`. Espaço e resultados em `reports/busca_hiperparametros.csv`.

## 6. Limiar e faixas de risco
Escolhidos nas predições da **validação temporal** dentro do treino (meses que o modelo não viu; o teste não participa):
- **Limiar = {_n(meta['limiar'], 3)}**: ponto de máximo F2. Na validação, sinaliza {_pct(meta['validacao_no_limiar']['pct_pedidos'])} dos pedidos, com
  recall de {_pct(meta['validacao_no_limiar']['recall'])} e precisão de {_pct(meta['validacao_no_limiar']['precisao'])}. O F2 privilegia encontrar atrasos e, como o sinal
  na compra é fraco, isso significa sinalizar muitos pedidos. Por isso a faixa média pede só uma ação barata (acompanhar a postagem).
- **Corte alto = {_n(meta['corte_alto'], 3)}**: percentil 90 dos escores de risco (ordenação) na validação. A faixa alta reúne os **10% de pedidos de
  maior risco**, critério de **capacidade**: o contato proativo é a ação mais cara, e ~1 em cada 10 pedidos é um volume que o
  atendimento consegue contatar. Na validação, essa faixa teve precisão de {_pct(meta['validacao_no_corte_alto']['precisao'])}
  ({_n(meta['validacao_no_corte_alto']['precisao'] / meta['taxa_base_validacao'], 1)}× a taxa base de {_pct(meta['taxa_base_validacao'])}) e concentrou {_pct(meta['validacao_no_corte_alto']['recall'])} dos atrasos.
  Critérios testados antes e descartados: precisão = 2× a base (a faixa média ficava vazia) e 4× a base (inatingível em meses de atraso alto).

| Faixa | Mensagem ao usuário |
|---|---|
| baixo (< {_n(meta['limiar'], 3)}) | {meta['faixas'][0]['mensagem']} |
| médio ({_n(meta['limiar'], 3)} a {_n(meta['corte_alto'], 3)}) | {meta['faixas'][1]['mensagem']} |
| alto (≥ {_n(meta['corte_alto'], 3)}) | {meta['faixas'][2]['mensagem']} |

> {texto_calib}

## 7. Resultados no TESTE (abr–ago/2018)
O teste foi consultado **duas vezes**: na primeira versão (seção 5.1) e nesta. **Nenhuma escolha** (features, modelo,
hiperparâmetros, limiar, faixas) usou o teste: a correção foi decidida pela validação temporal dentro do treino.

| Métrica | Modelo | Dummy (prior) |
|---|---|---|
| **PR-AUC** | **{_n(m['pr_auc'])}** | {_n(dm['pr_auc'])} |
| ROC-AUC | {_n(m['roc_auc'])} | 0,500 |
| F2 (no limiar) | {_n(m['f2'])} | {_n(dm['f2'])} |
| Recall | {_pct(m['recall'])} | {_pct(dm['recall'])} |
| Precisão | {_pct(m['precisao'])} | — |
| Acurácia balanceada | {_n(m['acuracia_balanceada'])} | {_n(dm['acuracia_balanceada'])} |
| Pedidos sinalizados (médio + alto) | {_pct(m['pct_sinalizados'])} | — |

Matriz de confusão no limiar: VP = {m['vp']}, FN = {m['fn']}, FP = {m['fp']}, VN = {m['vn']}.

**Faixas no teste:**

| Faixa | % dos pedidos | Taxa real de atraso | Lift sobre a média | % de todos os atrasos |
|---|---|---|---|---|
{linhas_fx}

A PR-AUC do teste é {_n(m['pr_auc'] / m['taxa_base'], 1)}× a do Dummy. Em termos práticos, as faixas concentram os atrasos: o
lift mostra quantas vezes a taxa de atraso da faixa supera a média.

## 8. Explicabilidade
- **Global** (permutation importance no teste: queda da PR-AUC ao embaralhar cada campo de entrada):

| Campo | Queda na PR-AUC |
|---|---|
{top_imp}

- **Local** (por predição): para cada grupo de features, quanto o escore de risco (ordenação) muda se ele for trocado pelo
  valor típico do treino. A API devolve os 3 fatores de maior impacto em linguagem simples, por exemplo
  "vendedor e cliente em UFs diferentes (~2000 km) (+)". O notebook 04 compara com SHAP.

## 9. Limitações e análise de erros
- **Sinal limitado na hora da compra.** O atraso depende muito do que acontece depois (transportadora, greves,
  volume do mês). O modelo **ordena** risco; ele não garante quem vai atrasar, e a maioria dos sinalizados chega no prazo.
- **Mudança no tempo:** a taxa de atraso varia de ~1% a ~19% por mês. O teste tem {_pct(m['taxa_base'])} de
  atrasos contra {_pct(meta['taxa_atraso_treino'])} no treino, por isso a precisão real depende do mês. É preciso **monitorar e retreinar**.
- **O desempenho varia muito entre os meses do teste.** O lift de {_n(m['pr_auc'] / m['taxa_base'], 1)} é do período inteiro. Mês a mês
  (`reports/desempenho_mensal_teste.csv`):

| Mês | Pedidos | Taxa de atraso | Lift da PR-AUC | % na faixa alta | Prazo prometido mediano (dias) |
|---|---|---|---|---|---|
{linhas_mes}

  O pior mês é {pior_mes.mes}, com lift {_n(pior_mes.lift_pr_auc, 2)} (1,0 = acaso): {texto_pior}.
  O prazo prometido mediano também mudou bastante entre os meses, e o prazo é o atributo mais importante do modelo
  (seção 8). É uma hipótese coerente para a variação, não uma causa comprovada.
- **A faixa alta passou dos 10% planejados:** foram {_pct(fx.loc['alto', 'pct_pedidos'])} no teste. O corte é um **valor fixo de escore**
  escolhido na validação; quando a distribuição dos escores muda, a parcela de pedidos acima dele também muda. Em uso real,
  o corte deve ser recalculado periodicamente pelo percentil 90 dos escores recentes. Não ajustamos com o teste para não contaminá-lo.
- **Desempenho por região do cliente** (teste, no limiar):

| Região | Pedidos | Taxa real | Recall | Taxa de falso positivo |
|---|---|---|---|---|
{linhas_reg}

  A região tem forte efeito logístico, e o modelo sinaliza mais as regiões distantes. Para o **atendimento**,
  isso significa mais contatos desnecessários no Norte e Nordeste. Para a **logística**, é um sinal legítimo de
  rota longa. Não é uso discriminatório porque não afeta preço nem acesso, mas deve ser monitorado
  (`reports/analise_erros.csv`).
- **Falsos negativos** são, em mediana, pedidos **na mesma UF e com prazo prometido curto** (perfil "entrega local
  rápida"), que atrasam por eventos posteriores à compra. Para o atendimento, esses clientes reclamam sem aviso prévio,
  então o processo reativo continua necessário (`reports/perfil_erros_mediana.csv`).
- **Muitos sinalizados:** o limiar de máximo F2 sinaliza cerca de metade dos pedidos do teste ({_pct(m['pct_sinalizados'])}). É o
  preço de encontrar {_pct(m['recall'])} dos atrasos com um sinal fraco. Por isso a faixa **média** pede só acompanhamento
  (barato), e o contato proativo fica para a **alta**. Se a operação não comportar esse volume, o limiar pode subir: a
  curva em `reports/limiar_curva.csv` mostra a troca entre recall e volume.
- **Escala do escore de risco (ordenação):** ver a nota da seção 6.
- **População:** treinado só com pedidos entregues. Pedidos que serão cancelados também recebem escore.

## 10. Versão e manutenção
- Retreinar quando: a taxa de atraso real se afastar da faixa histórica, o lift mensal da PR-AUC cair abaixo de
  {_n(LIFT_MINIMO, 1)} (o pior bloco da validação temporal teve {_n(pior_bloco, 2)}), ou mudar a política de prazos. Esse mínimo é um critério de
  operação, definido depois da análise do teste: não mudou o modelo, o limiar nem as faixas.
- Por esse critério, {texto_alerta}.
- Toda predição grava `versao_modelo`. A linhagem dos dados está em `reports/linhagem_dados.json`.
- Bibliotecas: {meta['versoes_bibliotecas']}.
"""
    (C.DOCS / "model_card.md").write_text(texto, encoding="utf-8")


if __name__ == "__main__":
    main()
