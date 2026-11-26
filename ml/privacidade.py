"""Fase 1 — Medição do risco de reidentificação (k-anonimato) antes e depois do tratamento.

Uso:  python ml/privacidade.py      (depois de prepare_data.py)

k-anonimato: para um conjunto de quase-identificadores (QIs), agrupamos os registros que têm
exatamente os mesmos valores. Se um grupo tem k = 1, aquele registro é ÚNICO: quem conhece
esses atributos de uma pessoa (ex.: vizinho que sabe o CEP e o dia em que ela comprou) a
encontra na base. Quanto maior o k mínimo, menor o risco. Referência usual: k >= 5.

Comparamos combinações de QIs disponíveis na junção BRUTA com as que sobram na base TRATADA
(o que efetivamente vai para o modelo e para o banco da aplicação).

Saída: reports/privacidade_k_anonimato.csv
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C  # noqa: E402


def k_anonimato(df: pd.DataFrame, qis: list[str]) -> dict:
    tam = df.groupby(qis, dropna=False).size()
    k_por_registro = df.groupby(qis, dropna=False)[qis[0]].transform("size")
    return {
        "grupos": int(len(tam)),
        "k_minimo": int(tam.min()),
        "k_mediano_por_registro": float(k_por_registro.median()),
        "pct_registros_unicos_k1": round(100 * (k_por_registro == 1).mean(), 2),
        "pct_registros_k_menor_5": round(100 * (k_por_registro < 5).mean(), 2),
    }


def faixa_valor(v: pd.Series) -> pd.Series:
    """Faixas de valor usadas na exportação/auditoria (generalização por intervalos)."""
    return pd.cut(v, [0, 50, 100, 200, 500, 1000, float("inf")],
                  labels=["ate_50", "50_100", "100_200", "200_500", "500_1000", "acima_1000"])


def cenarios(brutos: pd.DataFrame, tratados: pd.DataFrame) -> pd.DataFrame:
    b = brutos.copy()
    b["data_dia"] = b["data_compra"].dt.date
    t = tratados.copy()
    t["regiao_cliente"] = t["uf_cliente"].map(C.UF_PARA_REGIAO)
    t["mes_ano"] = t["data_compra"].dt.to_period("M").astype(str)
    t["dia_semana"] = t["data_compra"].dt.day_of_week
    t["mes"] = t["data_compra"].dt.month
    t["faixa_valor"] = faixa_valor(t["valor_produtos"])
    t["data_dia"] = t["data_compra"].dt.date

    linhas = [
        ("ANTES", "CEP (prefixo)", b, ["cep_prefixo_cliente"]),
        ("ANTES", "CEP + cidade + UF", b, ["cep_prefixo_cliente", "cidade_cliente", "uf_cliente"]),
        ("ANTES", "CEP + data/hora exata da compra", b, ["cep_prefixo_cliente", "data_compra"]),
        ("ANTES", "CEP + dia da compra", b, ["cep_prefixo_cliente", "data_dia"]),
        ("ANTES", "cidade + dia da compra + categoria", b, ["cidade_cliente", "data_dia", "categoria_principal"]),
        ("ANTES", "customer_unique_id (identificador direto)", b, ["cliente_id"]),
        ("DEPOIS", "UF", t, ["uf_cliente"]),
        ("DEPOIS", "UF + dia da compra (ainda no banco tratado)", t, ["uf_cliente", "data_dia"]),
        ("DEPOIS", "UF + mês/ano (como sai na exportação)", t, ["uf_cliente", "mes_ano"]),
        ("DEPOIS", "UF + mês + dia da semana", t, ["uf_cliente", "mes", "dia_semana"]),
        ("DEPOIS", "UF + mês/ano + categoria + faixa de valor (REJEITADO p/ exportação)", t, ["uf_cliente", "mes_ano", "categoria_principal", "faixa_valor"]),
        ("DEPOIS", "UF + mês/ano + faixa de valor", t, ["uf_cliente", "mes_ano", "faixa_valor"]),
        ("DEPOIS", "região + mês/ano + faixa de valor", t, ["regiao_cliente", "mes_ano", "faixa_valor"]),
        ("DEPOIS", "região + mês/ano + categoria + faixa de valor", t, ["regiao_cliente", "mes_ano", "categoria_principal", "faixa_valor"]),
    ]
    out = []
    for momento, nome, df, qis in linhas:
        out.append({"momento": momento, "quase_identificadores": nome, "colunas": "+".join(qis),
                    "registros": len(df), **k_anonimato(df, qis)})
    return pd.DataFrame(out)


def main() -> None:
    brutos = pd.read_parquet(C.DATA_PROCESSED / "pedidos_brutos.parquet")
    # comparação justa: mesma população (entregues na janela) antes e depois
    brutos = brutos[(brutos["pos_status"] == "delivered") & brutos["pos_data_entrega_cliente"].notna()
                    & brutos["data_compra"].between(C.INICIO_JANELA, C.FIM_JANELA) & brutos["qtd_itens"].notna()]
    tratados = pd.read_parquet(C.DATA_PROCESSED / "pedidos_tratados.parquet")
    res = cenarios(brutos, tratados)
    res.to_csv(C.REPORTS / "privacidade_k_anonimato.csv", index=False)
    with pd.option_context("display.width", 220, "display.max_colwidth", 60):
        print(res.drop(columns=["colunas"]).to_string(index=False))


if __name__ == "__main__":
    main()
