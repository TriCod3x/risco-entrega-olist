"""Fase 1 — Junção das tabelas Olist no nível PEDIDO, tratamento e pseudonimização.

Uso:  python ml/prepare_data.py

Saídas (todas geradas por este script, nunca editadas à mão):
  data/processed/pedidos_brutos.parquet    junção SEM tratamento (base do relatório "antes")
  data/processed/pedidos_tratados.parquet  junção tratada, pseudonimizada, população da variante B
  data/processed/centroides_uf.json        centro geográfico de cada UF (usado na feature de distância)
  reports/tratamento_passos.csv            quantas linhas cada passo de tratamento removeu/alterou
  reports/armadilhas_olist.csv             contagem de cada armadilha conhecida da base e como foi tratada

Princípio: a junção produz UMA linha por pedido com as colunas no "formato original" que a
API vai receber (data da compra, data estimada, UFs, itens, pagamento...). Colunas que só
existem DEPOIS da compra (datas reais de entrega, status final) ficam com prefixo "pos_" e
servem apenas para construir o alvo e para análise de erros — o train.py as remove.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C  # noqa: E402

DATAS_ORDERS = [
    "order_purchase_timestamp",
    "order_approved_at",
    "order_delivered_carrier_date",
    "order_delivered_customer_date",
    "order_estimated_delivery_date",
]


# =========================================================================================
# 1. Leitura
# =========================================================================================
def carregar_brutos(pasta: Path = C.DATA_RAW) -> dict[str, pd.DataFrame]:
    faltando = [f for f in C.ARQUIVOS_RAW.values() if not (pasta / f).exists()]
    if faltando:
        raise FileNotFoundError(f"CSVs ausentes em {pasta}: {faltando}. Veja data/README.md")
    t = {nome: pd.read_csv(pasta / arq) for nome, arq in C.ARQUIVOS_RAW.items()}
    for col in DATAS_ORDERS:
        t["orders"][col] = pd.to_datetime(t["orders"][col])
    t["order_items"]["shipping_limit_date"] = pd.to_datetime(t["order_items"]["shipping_limit_date"])
    for col in ["review_creation_date", "review_answer_timestamp"]:
        t["order_reviews"][col] = pd.to_datetime(t["order_reviews"][col])
    return t


# =========================================================================================
# 2. Agregações (várias linhas por pedido -> uma linha por pedido)
# =========================================================================================
def agregar_itens(items: pd.DataFrame, products: pd.DataFrame, sellers: pd.DataFrame) -> pd.DataFrame:
    """Cada linha de order_items é UMA unidade (order_item_id = 1, 2, 3...).

    - categoria/vendedor "principal" = do item de MAIOR preço: é o que mais pesa na
      experiência do cliente e no valor do pedido (alternativa "categoria mais frequente"
      empata muito em pedidos de 2 itens diferentes).
    - peso e volume são somados porque o pacote inteiro é o que a transportadora leva.
    """
    it = items.merge(products, on="product_id", how="left").merge(sellers, on="seller_id", how="left")
    it["volume_cm3"] = it["product_length_cm"] * it["product_height_cm"] * it["product_width_cm"]

    principal = (
        it.sort_values(["order_id", "price", "order_item_id"], ascending=[True, False, True])
        .drop_duplicates("order_id")
        .set_index("order_id")[["product_category_name", "seller_id", "seller_state", "seller_city", "seller_zip_code_prefix"]]
    )
    ag = it.groupby("order_id").agg(
        qtd_itens=("order_item_id", "size"),
        qtd_produtos_distintos=("product_id", "nunique"),
        qtd_vendedores=("seller_id", "nunique"),
        valor_produtos=("price", "sum"),
        valor_frete=("freight_value", "sum"),
        # min_count=len do grupo -> se QUALQUER item não tem peso, o total fica nulo
        # (somar só os conhecidos subestimaria o peso; preferimos deixar a imputação decidir).
        peso_total_g=("product_weight_g", lambda s: s.sum(min_count=len(s))),
        volume_total_cm3=("volume_cm3", lambda s: s.sum(min_count=len(s))),
        menor_peso_item_g=("product_weight_g", "min"),
        pos_prazo_postagem_vendedor=("shipping_limit_date", "max"),  # = aprovação + N dias
    )
    ag = ag.join(principal).rename(
        columns={
            "product_category_name": "categoria_principal",
            "seller_id": "vendedor_id",
            "seller_state": "uf_vendedor",
            "seller_city": "cidade_vendedor",
            "seller_zip_code_prefix": "cep_prefixo_vendedor",
        }
    )
    return ag


def agregar_pagamentos(pays: pd.DataFrame) -> pd.DataFrame:
    """Um pedido pode ter vários pagamentos (ex.: cartão + voucher).

    - tipo_pagamento = o tipo com MAIOR valor somado no pedido (o meio "de verdade").
    - parcelas = máximo de parcelas entre as linhas (só cartão de crédito parcela).
    """
    por_tipo = pays.groupby(["order_id", "payment_type"])["payment_value"].sum().reset_index()
    tipo_principal = (
        por_tipo.sort_values(["order_id", "payment_value"], ascending=[True, False])
        .drop_duplicates("order_id")
        .set_index("order_id")["payment_type"]
    )
    ag = pays.groupby("order_id").agg(
        parcelas=("payment_installments", "max"),
        valor_pago=("payment_value", "sum"),
        qtd_pagamentos=("payment_sequential", "size"),
    )
    ag["tipo_pagamento"] = tipo_principal
    return ag


# =========================================================================================
# 3. Junção no nível pedido (SEM tratamento — é a base do relatório de qualidade "antes")
# =========================================================================================
def montar_pedidos(t: dict[str, pd.DataFrame]) -> pd.DataFrame:
    o = t["orders"].set_index("order_id")
    cli = t["customers"].set_index("customer_id")

    df = pd.DataFrame(index=o.index)
    df["cliente_id"] = o["customer_id"].map(cli["customer_unique_id"])  # a PESSOA, não o id do pedido
    df["cep_prefixo_cliente"] = o["customer_id"].map(cli["customer_zip_code_prefix"])
    df["cidade_cliente"] = o["customer_id"].map(cli["customer_city"])
    df["uf_cliente"] = o["customer_id"].map(cli["customer_state"])

    df["data_compra"] = o["order_purchase_timestamp"]
    df["data_estimada_entrega"] = o["order_estimated_delivery_date"]

    df = df.join(agregar_itens(t["order_items"], t["products"], t["sellers"]))
    df = df.join(agregar_pagamentos(t["order_payments"]))

    # Informação só disponível DEPOIS da compra (vazamento) — prefixo pos_
    df["pos_status"] = o["order_status"]
    df["pos_data_aprovacao"] = o["order_approved_at"]
    df["pos_data_envio_transportadora"] = o["order_delivered_carrier_date"]
    df["pos_data_entrega_cliente"] = o["order_delivered_customer_date"]

    # Avaliação: entra na junção bruta só para documentar a armadilha das múltiplas
    # avaliações. É REMOVIDA no tratamento (vazamento na variante B + minimização).
    rv = t["order_reviews"].sort_values("review_answer_timestamp")
    df["pos_qtd_avaliacoes"] = rv.groupby("order_id").size()
    df["pos_nota_avaliacao"] = rv.drop_duplicates("order_id", keep="last").set_index("order_id")["review_score"]
    df["pos_tem_comentario"] = rv.groupby("order_id")["review_comment_message"].apply(lambda s: s.notna().any())

    df.index.name = "pedido_id"
    return df.reset_index()


# =========================================================================================
# 4. Geolocalização: centroides por UF
# =========================================================================================
def centroides_uf(geo: pd.DataFrame) -> tuple[dict[str, list[float]], dict[str, int]]:
    """O geolocation tem ~1 milhão de linhas e vários lat/long para o MESMO prefixo de CEP.

    Decisão: NÃO usamos lat/long nem CEP no modelo (quase-identificadores: localizam a
    residência). Usamos a geolocalização só para calcular o centro de cada UF (mediana —
    robusta a pontos errados), e daí a distância aproximada entre UF do cliente e UF do
    vendedor. Assim aproveitamos a informação geográfica sem guardar dado pessoal.
    """
    b = C.BBOX_BRASIL
    dentro = geo["geolocation_lat"].between(b["lat_min"], b["lat_max"]) & geo["geolocation_lng"].between(
        b["lng_min"], b["lng_max"]
    )
    uf_ok = geo["geolocation_state"].isin(C.UFS_VALIDAS)
    limpo = geo[dentro & uf_ok]
    cent = limpo.groupby("geolocation_state")[["geolocation_lat", "geolocation_lng"]].median().round(4)
    stats = {
        "linhas_geolocation": int(len(geo)),
        "linhas_fora_do_brasil": int((~dentro).sum()),
        "linhas_uf_invalida": int((~uf_ok).sum()),
        "linhas_usadas_centroides": int(len(limpo)),
    }
    return {uf: [float(r.geolocation_lat), float(r.geolocation_lng)] for uf, r in cent.iterrows()}, stats


# =========================================================================================
# 5. Pseudonimização
# =========================================================================================
def pseudonimizar(serie: pd.Series, salt: bytes, prefixo: str) -> pd.Series:
    """HMAC-SHA256(salt, id) truncado em 16 hex (64 bits).

    Por que HMAC e não sha256(id) puro: os IDs do Olist são públicos no Kaggle; sem um
    segredo, qualquer pessoa recalcula o hash e reidentifica (ataque de dicionário).
    Com salt guardado fora do repositório (.env) o hash só é reproduzível por quem tem o
    segredo. Continua sendo dado PESSOAL (LGPD: art. 13 §4º define pseudonimização; o art. 12 só exclui da lei o dado anonimizado).
    """
    def h(v):
        if pd.isna(v):
            return pd.NA
        return prefixo + hmac.new(salt, str(v).encode(), hashlib.sha256).hexdigest()[:16]

    return serie.map(h)


# =========================================================================================
# 6. Tratamento
# =========================================================================================
def tratar(brutos: pd.DataFrame, salt: bytes) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Aplica, em ordem, cada decisão de tratamento e registra o efeito de cada passo."""
    df = brutos.copy()
    passos: list[dict] = []

    def reg(passo: str, acao: str, justificativa: str, afetadas: int):
        passos.append({"passo": passo, "acao": acao, "linhas_afetadas": int(afetadas),
                       "linhas_restantes": int(len(df)), "justificativa": justificativa})

    reg("0_inicio", "junção no nível pedido", "1 linha por order_id", 0)

    # --- População da variante B ------------------------------------------------------
    m = df["pos_status"] != "delivered"
    df = df[~m]
    reg("1_status", "remove pedidos com status final != delivered", "canceled/unavailable nunca são "
        "entregues e shipped/invoiced/processing/created/approved ainda não têm desfecho: não há como "
        "saber se atrasariam (alvo indefinido)", m.sum())

    m = df["pos_data_entrega_cliente"].isna()
    df = df[~m]
    reg("2_sem_data_entrega", "remove 'delivered' sem data de entrega", "inconsistência: status diz "
        "entregue mas não há data; sem data não há alvo", m.sum())

    m = df["qtd_itens"].isna()
    df = df[~m]
    reg("3_sem_itens", "remove pedidos sem itens", "sem itens não há preço, frete, peso nem categoria "
        "(completude); dado não confiável", m.sum())

    m = (df["data_compra"] < C.INICIO_JANELA) | (df["data_compra"] > C.FIM_JANELA)
    df = df[~m]
    reg("4_janela_temporal", f"mantém compras entre {C.INICIO_JANELA[:10]} e {C.FIM_JANELA[:10]}",
        "tempestividade: 2016 tem meses sem pedidos (fase de implantação da plataforma); a partir de "
        "set/2018 só sobram pedidos já entregues de um conjunto ainda em trânsito (censura que "
        "subestimaria atrasos)", m.sum())

    # --- Datas fora de ordem: registradas, NÃO removidas --------------------------------
    m = df["pos_data_envio_transportadora"] < df["data_compra"]
    reg("5a_envio_antes_compra", "mantém (apenas sinaliza)", "a data de envio é vazamento e não entra "
        "no modelo; o alvo usa só entrega x estimada, que estão consistentes", m.sum())
    m = df["pos_data_entrega_cliente"] < df["pos_data_envio_transportadora"]
    reg("5b_entrega_antes_envio", "mantém (apenas sinaliza)", "mesmo motivo; entrega >= compra vale "
        "em 100% dos casos, então a data de entrega é plausível", m.sum())

    # --- Correções de valores -------------------------------------------------------------
    m = df["parcelas"] == 0
    df.loc[m, "parcelas"] = 1
    reg("6_parcelas_zero", "parcelas 0 -> 1", "acurácia: não existe compra em 0 parcelas; 0 aparece "
        "em pagamentos à vista, então 1 é a interpretação de domínio", m.sum())

    m = (df["parcelas"] > 1) & (df["tipo_pagamento"] != "credit_card")
    df.loc[m, "parcelas"] = 1
    reg("6b_parcelas_fora_do_credito", "parcelas -> 1 quando o meio principal não é cartão de crédito",
        "consistência: nos CSVs nenhuma linha fora do cartão tem parcelas > 1; os casos vêm de pedidos "
        "mistos (voucher + cartão) em que o voucher teve o maior valor. Na API a mesma regra (CON-04) é "
        "exigida do usuário", m.sum())

    m = df["tipo_pagamento"] == "not_defined"
    df.loc[m, "tipo_pagamento"] = np.nan
    reg("7_pagamento_not_defined", "not_defined -> nulo", "valor fora do domínio; vira faltante e é "
        "imputado no Pipeline", m.sum())

    m = df["menor_peso_item_g"] <= 0
    df.loc[m, "peso_total_g"] = np.nan
    reg("8_peso_zero", "peso total -> nulo quando algum item tem peso 0", "acurácia: produto físico "
        "não pesa 0 g; imputado pela mediana no Pipeline", m.sum())

    m = df["categoria_principal"].isna()
    df.loc[m, "categoria_principal"] = C.CATEGORIA_DESCONHECIDA
    reg("9_sem_categoria", f"categoria nula -> '{C.CATEGORIA_DESCONHECIDA}'", "completude: a ausência "
        "de categoria é informação (cadastro incompleto do vendedor), por isso vira categoria própria "
        "em vez de ser imputada pela moda", m.sum())

    # --- Alvo ---------------------------------------------------------------------------
    # A data estimada não tem horário (sempre 00:00). Comparar o timestamp de entrega
    # com ela marcaria como "atrasado" quem recebeu NO dia prometido à tarde. Por isso
    # comparamos só a data (dia): atrasado = entregue em dia POSTERIOR ao prometido.
    df[C.ALVO] = (df["pos_data_entrega_cliente"].dt.normalize() > df["data_estimada_entrega"]).astype(int)
    reg("10_alvo", "atrasado = data(entrega) > data(estimada)", "comparação por dia; ver docstring", 0)

    # --- Proteção de dados pessoais -----------------------------------------------------
    df["pedido_id"] = pseudonimizar(df["pedido_id"], salt, "P")
    df["cliente_id"] = pseudonimizar(df["cliente_id"], salt, "C")
    df["vendedor_id"] = pseudonimizar(df["vendedor_id"], salt, "V")
    reg("11_pseudonimizacao", "HMAC-SHA256 com salt em pedido_id, cliente_id, vendedor_id",
        "segurança/necessidade: mantém a capacidade de ligar registros sem expor o ID original", len(df))

    removidas = ["cep_prefixo_cliente", "cidade_cliente", "cep_prefixo_vendedor", "cidade_vendedor",
                 "pos_qtd_avaliacoes", "pos_nota_avaliacao", "pos_tem_comentario", "menor_peso_item_g"]
    df = df.drop(columns=removidas)
    reg("12_remocao", "remove CEP, cidade (cliente e vendedor) e todo dado de avaliação",
        "necessidade/minimização: CEP+cidade são quase-identificadores e a UF basta; avaliação é "
        "posterior à entrega (vazamento) e o texto livre pode conter dados pessoais", 0)

    for col in ["qtd_itens", "qtd_produtos_distintos", "qtd_vendedores", "parcelas", "qtd_pagamentos"]:
        df[col] = df[col].astype("Int64")  # contagens são inteiras (o float vinha do join)
    df = df.reset_index(drop=True)
    return df, pd.DataFrame(passos)


# =========================================================================================
# 7. Armadilhas conhecidas da base (contadas nos dados brutos)
# =========================================================================================
def contar_armadilhas(t: dict[str, pd.DataFrame], brutos: pd.DataFrame, geo_stats: dict) -> pd.DataFrame:
    o, rv, geo, pr = t["orders"], t["order_reviews"], t["geolocation"], t["products"]
    trad = set(t["category_translation"]["product_category_name"])
    cats_sem_trad = sorted(set(pr["product_category_name"].dropna()) - trad)
    rv_por_pedido = rv.groupby("order_id").size()
    geo_por_prefixo = geo.groupby("geolocation_zip_code_prefix").size()
    coords_por_prefixo = geo.groupby("geolocation_zip_code_prefix")[["geolocation_lat", "geolocation_lng"]].nunique().max(axis=1)
    cidades_grafias = geo.groupby("geolocation_zip_code_prefix")["geolocation_city"].nunique()

    linhas = [
        ("pedidos com mais de uma avaliação", int((rv_por_pedido > 1).sum()),
         "irrelevante para o alvo B; na junção bruta guardamos a avaliação mais recente (review_answer_timestamp) e no tratamento removemos tudo de order_reviews"),
        ("review_id repetido (mesma avaliação ligada a vários pedidos)", int(rv["review_id"].duplicated(keep=False).sum()),
         "review_id não é chave; a chave usada é order_id. Tabela descartada no tratamento"),
        ("pedidos sem avaliação", int((~o["order_id"].isin(rv["order_id"])).sum()),
         "não afeta B (o alvo vem das datas); seria perda de exemplos na variante A"),
        ("pedidos com status canceled", int((o["order_status"] == "canceled").sum()), "fora da população B (passo 1)"),
        ("pedidos com status unavailable", int((o["order_status"] == "unavailable").sum()), "fora da população B (passo 1)"),
        ("pedidos em andamento (shipped/invoiced/processing/created/approved)",
         int(o["order_status"].isin(["shipped", "invoiced", "processing", "created", "approved"]).sum()),
         "fora da população B: desfecho desconhecido (passo 1)"),
        ("aprovação nula", int(o["order_approved_at"].isna().sum()), "coluna não usada (decisão no momento da compra)"),
        ("envio à transportadora nulo", int(o["order_delivered_carrier_date"].isna().sum()), "coluna é vazamento; não usada"),
        ("entrega ao cliente nula", int(o["order_delivered_customer_date"].isna().sum()), "sem alvo; removidos (passos 1 e 2)"),
        ("delivered sem data de entrega", int(((o["order_status"] == "delivered") & o["order_delivered_customer_date"].isna()).sum()), "removidos (passo 2)"),
        ("não entregue mas com data de entrega", int(((o["order_status"] != "delivered") & o["order_delivered_customer_date"].notna()).sum()), "removidos junto com o status (passo 1)"),
        ("envio à transportadora antes da compra", int((o["order_delivered_carrier_date"] < o["order_purchase_timestamp"]).sum()), "mantidos e sinalizados (passo 5a)"),
        ("entrega ao cliente antes do envio", int((o["order_delivered_customer_date"] < o["order_delivered_carrier_date"]).sum()), "mantidos e sinalizados (passo 5b)"),
        ("entrega ao cliente antes da compra", int((o["order_delivered_customer_date"] < o["order_purchase_timestamp"]).sum()), "regra verificada: zero casos"),
        ("data estimada <= compra", int((o["order_estimated_delivery_date"] <= o["order_purchase_timestamp"]).sum()), "regra verificada: zero casos"),
        ("pedidos sem itens", int(brutos["qtd_itens"].isna().sum()), "removidos (passo 3)"),
        ("pedidos sem pagamento", int((~o["order_id"].isin(t["order_payments"]["order_id"])).sum()), "tipo e parcelas imputados no Pipeline"),
        ("produtos sem categoria", int(pr["product_category_name"].isna().sum()), f"viram '{C.CATEGORIA_DESCONHECIDA}' (passo 9)"),
        ("categorias sem tradução", len(cats_sem_trad), f"{cats_sem_trad}: tradução manual em config.TRADUCOES_FALTANTES; a feature usa o nome em português"),
        ("produtos sem peso/dimensões", int(pr["product_weight_g"].isna().sum()), "total do pedido fica nulo e é imputado pela mediana"),
        ("produtos com peso 0 g", int((pr["product_weight_g"] <= 0).sum()), "peso vira nulo (passo 8)"),
        ("prefixos de CEP com mais de uma linha no geolocation", int((geo_por_prefixo > 1).sum()), "lat/long não usados; centroide por UF pela mediana"),
        ("máximo de pares lat/long distintos para um mesmo prefixo", int(coords_por_prefixo.max()), "idem"),
        ("prefixos com mais de uma grafia de cidade (ex.: niteroi/niterói)", int((cidades_grafias > 1).sum()), "cidade não é usada (removida no passo 12)"),
        ("pontos do geolocation fora do Brasil", geo_stats["linhas_fora_do_brasil"], "descartados do cálculo dos centroides"),
        ("pagamentos com parcelas = 0", int((t["order_payments"]["payment_installments"] == 0).sum()), "parcelas -> 1 (passo 6)"),
        ("pagamentos com tipo not_defined", int((t["order_payments"]["payment_type"] == "not_defined").sum()), "vira nulo (passo 7)"),
        ("clientes (customer_unique_id) com mais de um pedido", int((t["customers"]["customer_unique_id"].value_counts() > 1).sum()),
         "customer_id muda a cada pedido; a pessoa é o customer_unique_id, que é pseudonimizado"),
    ]
    return pd.DataFrame(linhas, columns=["armadilha", "ocorrencias", "tratamento"])


# =========================================================================================
# 8. Linhagem: hash de cada arquivo de entrada e saída
# =========================================================================================
def sha256_arquivo(caminho: Path) -> str:
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def gravar_manifesto(n_brutos: int, n_tratados: int) -> None:
    """Registra QUAIS arquivos geraram QUAL saída (hash SHA-256). Se alguém trocar um CSV,
    o hash muda e a linhagem mostra que o modelo foi treinado com outra versão dos dados."""
    manifesto = {
        "versao_dados": C.VERSAO_DADOS,
        "gerado_em": pd.Timestamp.now().isoformat(timespec="seconds"),
        "script": "ml/prepare_data.py",
        "fonte": "Brazilian E-Commerce Public Dataset by Olist (Kaggle, CC BY-NC-SA 4.0)",
        "entradas": {arq: sha256_arquivo(C.DATA_RAW / arq) for arq in C.ARQUIVOS_RAW.values()},
        "saidas": {
            "pedidos_brutos.parquet": {"linhas": n_brutos},
            "pedidos_tratados.parquet": {"linhas": n_tratados,
                                         "sha256": sha256_arquivo(C.DATA_PROCESSED / "pedidos_tratados.parquet")},
            "centroides_uf.json": {"sha256": sha256_arquivo(C.DATA_PROCESSED / "centroides_uf.json")},
        },
    }
    (C.REPORTS / "linhagem_dados.json").write_text(json.dumps(manifesto, indent=2, ensure_ascii=False), encoding="utf-8")


# =========================================================================================
def main() -> None:
    C.DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
    C.REPORTS.mkdir(parents=True, exist_ok=True)
    salt = C.salt_pseudonimizacao()

    print("Lendo CSVs de", C.DATA_RAW)
    t = carregar_brutos()
    brutos = montar_pedidos(t)
    print(f"Junção bruta: {len(brutos)} pedidos x {brutos.shape[1]} colunas")

    cent, geo_stats = centroides_uf(t["geolocation"])
    tratados, passos = tratar(brutos, salt)
    armadilhas = contar_armadilhas(t, brutos, geo_stats)

    # A junção bruta contém IDs originais e CEP: fica só em data/processed (fora do Git)
    brutos.to_parquet(C.DATA_PROCESSED / "pedidos_brutos.parquet", index=False)
    tratados.to_parquet(C.DATA_PROCESSED / "pedidos_tratados.parquet", index=False)
    (C.DATA_PROCESSED / "centroides_uf.json").write_text(
        json.dumps({"versao_dados": C.VERSAO_DADOS, "fonte": "olist_geolocation (mediana por UF)", **geo_stats,
                    "centroides": cent}, indent=2, ensure_ascii=False), encoding="utf-8")
    passos.to_csv(C.REPORTS / "tratamento_passos.csv", index=False)
    armadilhas.to_csv(C.REPORTS / "armadilhas_olist.csv", index=False)
    gravar_manifesto(len(brutos), len(tratados))

    print(passos[["passo", "linhas_afetadas", "linhas_restantes"]].to_string(index=False))
    print(f"\nTratados: {len(tratados)} pedidos | atrasados: {tratados[C.ALVO].sum()} "
          f"({100 * tratados[C.ALVO].mean():.2f}%)")


if __name__ == "__main__":
    main()
