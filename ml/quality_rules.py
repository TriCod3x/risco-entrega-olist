"""Fase 1 — Regras de qualidade de dados (acurácia, completude, consistência, tempestividade,
unicidade e integridade) e relatório ANTES x DEPOIS do tratamento.

Uso:  python ml/quality_rules.py     (precisa de ml/prepare_data.py rodado antes)

Cada regra é declarada UMA vez neste arquivo, com:
  - a função que valida (devolve uma Series booleana: True = registro válido; NaN = não avaliado)
  - se ela vale para um caso individual (na_api=True) e, nesse caso, como ela foi
    reimplementada no back-end Java (campo do DTO + anotação / validador).
A tabela "regra Python  x  regra na API" do reports/relatorio_qualidade.md é gerada a partir daqui,
então os dois lados nunca divergem sem que alguém perceba.

Saídas:
  reports/qualidade_regras.csv   uma linha por regra, com violações antes e depois
  reports/relatorio_qualidade.md relatório legível (vai junto com a documentação)
"""
from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C  # noqa: E402

L = C.LIMITES


@dataclass(frozen=True)
class Regra:
    id: str
    dimensao: str          # acurácia | completude | consistência | tempestividade | unicidade | integridade
    descricao: str
    nivel: str             # "pedido" (aplicada à junção) ou "tabela" (aplicada aos CSVs brutos)
    checar: Callable       # recebe DataFrame (pedido) ou dict de tabelas (tabela); devolve Series bool/NaN
    na_api: bool = False
    api: str = ""          # equivalente no back-end (campo do DTO -> validação)


def _faixa(s: pd.Series, lo=None, hi=None) -> pd.Series:
    """True/False onde há valor; NaN onde é nulo (nulo é problema de COMPLETUDE, não de acurácia)."""
    ok = pd.Series(True, index=s.index)
    if lo is not None:
        ok &= s >= lo
    if hi is not None:
        ok &= s <= hi
    return ok.where(s.notna())


def _no_dominio(s: pd.Series, dominio) -> pd.Series:
    return s.isin(dominio).where(s.notna())


def _prazo_dias(df):
    return (df["data_estimada_entrega"] - df["data_compra"]).dt.total_seconds() / 86400


def categorias_validas() -> list[str]:
    """Domínio de categoria = nomes da tabela de tradução + as 2 sem tradução + 'sem_categoria'.
    O mesmo conjunto vai para o input_schema.json e para os selects do front-end."""
    trad = pd.read_csv(C.DATA_RAW / C.ARQUIVOS_RAW["category_translation"])
    return sorted(set(trad["product_category_name"]) | set(C.TRADUCOES_FALTANTES) | {C.CATEGORIA_DESCONHECIDA})


OBRIGATORIOS = ["data_compra", "data_estimada_entrega", "uf_cliente", "uf_vendedor", "categoria_principal",
                "qtd_itens", "qtd_vendedores", "valor_produtos", "valor_frete", "tipo_pagamento", "parcelas"]


def regras_pedido() -> list[Regra]:
    cats = categorias_validas()
    return [
        # ------------------------------------------------------------------ acurácia
        Regra("ACU-01", "acurácia", "valor dos produtos > 0", "pedido",
              lambda d: (d["valor_produtos"] > 0).where(d["valor_produtos"].notna()), True,
              "valorProdutos: @NotNull @Positive"),
        Regra("ACU-02", "acurácia", "valor do frete >= 0", "pedido",
              lambda d: (d["valor_frete"] >= 0).where(d["valor_frete"].notna()), True,
              "valorFrete: @NotNull @PositiveOrZero"),
        Regra("ACU-03", "acurácia", f"parcelas entre {L['parcelas_min']} e {L['parcelas_max']}", "pedido",
              lambda d: _faixa(d["parcelas"], L["parcelas_min"], L["parcelas_max"]), True,
              f"parcelas: @NotNull @Min({L['parcelas_min']}) @Max({L['parcelas_max']})"),
        Regra("ACU-04", "acurácia", "UF do cliente é uma das 27 UFs", "pedido",
              lambda d: _no_dominio(d["uf_cliente"], C.UFS_VALIDAS), True,
              "ufCliente: @NotNull enum Uf (27 valores) -> 400 se inválida"),
        Regra("ACU-05", "acurácia", "UF do vendedor é uma das 27 UFs", "pedido",
              lambda d: _no_dominio(d["uf_vendedor"], C.UFS_VALIDAS), True,
              "ufVendedor: @NotNull enum Uf"),
        Regra("ACU-06", "acurácia", "peso total > 0 g", "pedido",
              lambda d: (d["peso_total_g"] > 0).where(d["peso_total_g"].notna()), True,
              "pesoTotalG: @NotNull @Positive"),
        Regra("ACU-07", "acurácia", "volume total > 0 cm³", "pedido",
              lambda d: (d["volume_total_cm3"] > 0).where(d["volume_total_cm3"].notna()), True,
              "volumeTotalCm3: @NotNull @Positive"),
        Regra("ACU-08", "acurácia", f"tipo de pagamento em {C.TIPOS_PAGAMENTO_VALIDOS}", "pedido",
              lambda d: d["tipo_pagamento"].isin(C.TIPOS_PAGAMENTO_VALIDOS).where(d["tipo_pagamento"].notna()), True,
              "tipoPagamento: @NotNull enum TipoPagamento"),
        Regra("ACU-09", "acurácia", f"categoria pertence ao catálogo ({len(cats)} valores)", "pedido",
              lambda d: _no_dominio(d["categoria_principal"], cats), True,
              "categoriaPrincipal: @NotBlank + CategoriaValidator (lista do input_schema) -> 422"),
        Regra("ACU-10", "acurácia", f"qtd. de itens entre {L['qtd_itens_min']} e {L['qtd_itens_max']}", "pedido",
              lambda d: _faixa(d["qtd_itens"], L["qtd_itens_min"], L["qtd_itens_max"]), True,
              f"qtdItens: @NotNull @Min({L['qtd_itens_min']}) @Max({L['qtd_itens_max']})"),
        Regra("ACU-11", "acurácia", "valores dentro de limites plausíveis (produtos <= 50 mil, frete <= 5 mil, "
              "peso <= 500 kg, volume <= 10 m³)", "pedido",
              lambda d: ((d["valor_produtos"] <= L["valor_produtos_max"]) & (d["valor_frete"] <= L["valor_frete_max"])
                         & (d["peso_total_g"].fillna(0) <= L["peso_total_max_g"])
                         & (d["volume_total_cm3"].fillna(0) <= L["volume_total_max_cm3"])).where(d["valor_produtos"].notna()),
              True, "@DecimalMax / @Max nos 4 campos"),
        # ---------------------------------------------------------------- completude
        Regra("COM-01", "completude", "campos obrigatórios preenchidos (" + ", ".join(OBRIGATORIOS) + ")", "pedido",
              lambda d: d[OBRIGATORIOS].notna().all(axis=1), True, "@NotNull / @NotBlank em todos esses campos -> 400"),
        Regra("COM-02", "completude", "peso e volume preenchidos", "pedido",
              lambda d: d[["peso_total_g", "volume_total_cm3"]].notna().all(axis=1), True,
              "pesoTotalG, volumeTotalCm3: @NotNull (no treino, o faltante é imputado pela mediana no Pipeline)"),
        # -------------------------------------------------------------- consistência
        Regra("CON-01", "consistência", "data estimada de entrega posterior à compra", "pedido",
              lambda d: (d["data_estimada_entrega"] > d["data_compra"]).where(d["data_compra"].notna()), True,
              "@AssertTrue isDataEstimadaPosteriorACompra() no DTO -> 400"),
        Regra("CON-02", "consistência", f"prazo prometido entre {L['prazo_prometido_min_dias']} e "
              f"{L['prazo_prometido_max_dias']} dias", "pedido",
              lambda d: _faixa(_prazo_dias(d), L["prazo_prometido_min_dias"], L["prazo_prometido_max_dias"]), True,
              "@AssertTrue isPrazoPlausivel() no DTO -> 400"),
        Regra("CON-03", "consistência", "qtd. de vendedores <= qtd. de itens", "pedido",
              lambda d: (d["qtd_vendedores"] <= d["qtd_itens"]).where(d["qtd_itens"].notna()), True,
              "@AssertTrue isVendedoresAteItens() no DTO -> 400"),
        Regra("CON-04", "consistência", "parcelamento (> 1) só em cartão de crédito", "pedido",
              lambda d: ((d["parcelas"] <= 1) | (d["tipo_pagamento"] == "credit_card")).where(d["parcelas"].notna()), True,
              "@AssertTrue isParcelamentoSoNoCredito() no DTO -> 400"),
        Regra("CON-05", "consistência", "valor pago = produtos + frete (tolerância R$ 1)", "pedido",
              lambda d: ((d["valor_pago"] - d["valor_produtos"] - d["valor_frete"]).abs() <= 1)
              .where(d["valor_pago"].notna() & d["valor_produtos"].notna())),
        Regra("CON-06", "consistência", "status 'delivered' <=> existe data de entrega", "pedido",
              lambda d: (d["pos_status"].eq("delivered") == d["pos_data_entrega_cliente"].notna())),
        Regra("CON-07", "consistência", "ordem das datas: compra <= envio à transportadora <= entrega", "pedido",
              lambda d: ((d["data_compra"] <= d["pos_data_envio_transportadora"])
                         & (d["pos_data_envio_transportadora"] <= d["pos_data_entrega_cliente"]))
              .where(d["pos_data_envio_transportadora"].notna() & d["pos_data_entrega_cliente"].notna())),
        # ----------------------------------------------------------- tempestividade
        Regra("TEM-01", "tempestividade", f"compra dentro da janela de dados confiáveis "
              f"({C.INICIO_JANELA[:10]} a {C.FIM_JANELA[:10]})", "pedido",
              lambda d: d["data_compra"].between(C.INICIO_JANELA, C.FIM_JANELA)),
        Regra("TEM-02", "tempestividade", "data da compra não está no futuro", "pedido",
              lambda d: (d["data_compra"] <= pd.Timestamp.now()).where(d["data_compra"].notna()), True,
              "dataCompra: @NotNull @PastOrPresent"),
        Regra("TEM-03", "tempestividade", "pedido com desfecho conhecido (entregue) na data da extração", "pedido",
              lambda d: d["pos_data_entrega_cliente"].notna()),
        # ---------------------------------------------------------------- unicidade
        Regra("UNI-01", "unicidade", "um registro por pedido (pedido_id único)", "pedido",
              lambda d: ~d["pedido_id"].duplicated(keep=False)),
    ]


def regras_tabela() -> list[Regra]:
    def fk(t, filho, col, pai, col_pai):
        return t[filho][col].isin(t[pai][col_pai])

    b = C.BBOX_BRASIL
    return [
        Regra("T-UNI-01", "unicidade", "review_id único em order_reviews", "tabela",
              lambda t: ~t["order_reviews"]["review_id"].duplicated(keep=False)),
        Regra("T-UNI-02", "unicidade", "no máximo uma avaliação por pedido", "tabela",
              lambda t: ~t["order_reviews"]["order_id"].duplicated(keep=False)),
        Regra("T-UNI-03", "unicidade", "um único par lat/long por prefixo de CEP no geolocation", "tabela",
              lambda t: t["geolocation"].groupby("geolocation_zip_code_prefix")["geolocation_lat"].transform("nunique").eq(1)),
        Regra("T-INT-01", "integridade", "order_items -> orders, products, sellers (FK existe)", "tabela",
              lambda t: fk(t, "order_items", "order_id", "orders", "order_id")
              & fk(t, "order_items", "product_id", "products", "product_id")
              & fk(t, "order_items", "seller_id", "sellers", "seller_id")),
        Regra("T-INT-02", "integridade", "orders -> customers (FK existe)", "tabela",
              lambda t: fk(t, "orders", "customer_id", "customers", "customer_id")),
        Regra("T-INT-03", "integridade", "todo pedido tem ao menos um item", "tabela",
              lambda t: t["orders"]["order_id"].isin(t["order_items"]["order_id"])),
        Regra("T-ACU-01", "acurácia", "ponto do geolocation dentro do território brasileiro", "tabela",
              lambda t: t["geolocation"]["geolocation_lat"].between(b["lat_min"], b["lat_max"])
              & t["geolocation"]["geolocation_lng"].between(b["lng_min"], b["lng_max"])),
        Regra("T-ACU-02", "acurácia", "valor de cada pagamento > 0", "tabela",
              lambda t: t["order_payments"]["payment_value"] > 0),
        Regra("T-ACU-03", "acurácia", "peso do produto > 0 g", "tabela",
              lambda t: (t["products"]["product_weight_g"] > 0).where(t["products"]["product_weight_g"].notna())),
        Regra("T-COM-01", "completude", "produto com categoria", "tabela",
              lambda t: t["products"]["product_category_name"].notna()),
        Regra("T-COM-02", "completude", "categoria do produto tem tradução", "tabela",
              lambda t: t["products"]["product_category_name"].isin(t["category_translation"]["product_category_name"])
              .where(t["products"]["product_category_name"].notna())),
        Regra("T-COM-03", "completude", "pedido tem data de aprovação", "tabela",
              lambda t: t["orders"]["order_approved_at"].notna()),
    ]


def avaliar(regra: Regra, dados) -> dict:
    r = regra.checar(dados)
    r = pd.Series(r).astype("boolean")
    avaliados = int(r.notna().sum())
    viol = int((r == False).sum())  # noqa: E712  (NaN não conta)
    return {"avaliados": avaliados, "violacoes": viol, "pct": round(100 * viol / avaliados, 3) if avaliados else np.nan}


def relatorio(brutos: pd.DataFrame, tratados: pd.DataFrame, tabelas: dict | None) -> pd.DataFrame:
    linhas = []
    for rg in regras_pedido():
        a, d = avaliar(rg, brutos), avaliar(rg, tratados)
        linhas.append({"id": rg.id, "dimensao": rg.dimensao, "nivel": rg.nivel, "descricao": rg.descricao,
                       "avaliados_antes": a["avaliados"], "violacoes_antes": a["violacoes"], "pct_antes": a["pct"],
                       "avaliados_depois": d["avaliados"], "violacoes_depois": d["violacoes"], "pct_depois": d["pct"],
                       "na_api": rg.na_api, "equivalente_api": rg.api})
    if tabelas is not None:
        for rg in regras_tabela():
            a = avaliar(rg, tabelas)
            linhas.append({"id": rg.id, "dimensao": rg.dimensao, "nivel": rg.nivel, "descricao": rg.descricao,
                           "avaliados_antes": a["avaliados"], "violacoes_antes": a["violacoes"], "pct_antes": a["pct"],
                           "avaliados_depois": np.nan, "violacoes_depois": np.nan, "pct_depois": np.nan,
                           "na_api": False, "equivalente_api": ""})
    return pd.DataFrame(linhas)


def _md_tabela(df: pd.DataFrame) -> str:
    cols = list(df.columns)
    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for _, r in df.iterrows():
        out.append("| " + " | ".join("" if pd.isna(v) else str(v) for v in r) + " |")
    return "\n".join(out)


def gerar_markdown(rel: pd.DataFrame, n_brutos: int, n_tratados: int) -> str:
    p = rel[rel["nivel"] == "pedido"].copy()
    for c in ["violacoes_depois", "avaliados_depois"]:
        p[c] = p[c].astype(int)
    t = rel[rel["nivel"] == "tabela"]
    api = p[p["na_api"]][["id", "descricao", "equivalente_api"]]
    return f"""# Relatório de qualidade de dados — antes x depois do tratamento

> Gerado automaticamente por `ml/quality_rules.py` (versão dos dados: `{C.VERSAO_DADOS}`).
> Não edite à mão: rode `python ml/prepare_data.py && python ml/quality_rules.py`.

- **Antes**: junção bruta no nível pedido, sem nenhum tratamento — {n_brutos} pedidos.
- **Depois**: base tratada da variante B (entregues, janela 2017-01 a 2018-08) — {n_tratados} pedidos.
- "Avaliados" exclui nulos nas regras de acurácia (nulo é medido pela regra de completude).
- Violações que permanecem "depois" são analisadas em `notebooks/02_governanca_qualidade.ipynb`.

## Regras no nível do pedido

{_md_tabela(p[["id", "dimensao", "descricao", "avaliados_antes", "violacoes_antes", "pct_antes", "avaliados_depois", "violacoes_depois", "pct_depois"]])}

## Regras nas tabelas brutas (antes da junção)

Depois do tratamento essas tabelas deixam de existir isoladamente (viram colunas agregadas do pedido),
por isso só há medição "antes"; o tratamento de cada caso está em `reports/armadilhas_olist.csv`.

{_md_tabela(t[["id", "dimensao", "descricao", "avaliados_antes", "violacoes_antes", "pct_antes"]])}

## Regras que valem para um pedido individual -> reimplementadas na API Java

{_md_tabela(api)}
"""


def main() -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from prepare_data import carregar_brutos

    brutos = pd.read_parquet(C.DATA_PROCESSED / "pedidos_brutos.parquet")
    tratados = pd.read_parquet(C.DATA_PROCESSED / "pedidos_tratados.parquet")
    tabelas = carregar_brutos()
    rel = relatorio(brutos, tratados, tabelas)
    rel.to_csv(C.REPORTS / "qualidade_regras.csv", index=False)
    (C.REPORTS / "relatorio_qualidade.md").write_text(gerar_markdown(rel, len(brutos), len(tratados)), encoding="utf-8")
    with pd.option_context("display.width", 200, "display.max_colwidth", 45):
        print(rel[["id", "descricao", "violacoes_antes", "pct_antes", "violacoes_depois", "pct_depois"]].to_string(index=False))


if __name__ == "__main__":
    main()
