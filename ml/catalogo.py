"""Fase 1 — Catálogo e dicionário de dados gerado por código.

Uso:  python ml/catalogo.py      (depois de prepare_data.py)

Para cada coluna (das 9 tabelas brutas e das colunas criadas na junção/Pipeline) registra:
descrição, tipo, tabela de origem, valores válidos, responsável (papel de Data Steward),
% de faltantes (CALCULADO nos dados), classificação LGPD, confidencialidade, uso no projeto,
tratamento aplicado e justificativa.

Saídas: docs/catalogo_dados.csv  e  docs/catalogo_dados.md
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C  # noqa: E402
from olist_features import DESCRICOES_DERIVADAS, FEATURES_FORA_DO_MODELO, DerivarFeatures  # noqa: E402
from prepare_data import carregar_brutos  # noqa: E402

# Responsáveis (papel de Data Steward por domínio — ver docs/governanca.md, seção Papéis)
ST_LOG = "Steward de Logística"
ST_CRM = "Steward de Atendimento/CRM"
ST_CAT = "Steward de Catálogo"
ST_FIN = "Steward Financeiro"
ST_DS = "Steward de Dados do Modelo"

# Classificação LGPD (art. 5º): P = pessoal, PS = pessoal sensível, NP = não pessoal
P, PS, NP = "pessoal", "pessoal sensível", "não pessoal"
# Confidencialidade: público < interno < confidencial < restrito
PUB, INT, CONF, REST = "público", "interno", "confidencial", "restrito"

# Uso no projeto
FEAT = "feature do modelo"
ENT = "entrada do Pipeline (vira feature derivada)"
ALVO = "construção do alvo"
VAZ = "removida — vazamento"
MIN = "removida — minimização"
PSEUD = "identificador pseudonimizado (não é feature)"
JUN = "chave de junção (descartada após a junção)"
AGG = "agregada no pedido"
DER = "feature derivada (calculada no Pipeline)"
AUX = "auxiliar (qualidade/linhagem, não é feature)"

# (tabela, coluna): (descrição, tipo, valores válidos, responsável, LGPD, confidencialidade, uso, tratamento, justificativa)
BRUTAS = {
    # ---------------------------------------------------------------- orders
    ("orders", "order_id"): ("identificador do pedido", "texto (hash 32)", "único", ST_LOG, P, CONF, PSEUD,
        "HMAC-SHA256 com salt -> pedido_id", "liga o pedido a uma pessoa (identificador indireto); precisamos dele para rastrear predições, mas não do valor original"),
    ("orders", "customer_id"): ("id do cliente NAQUELE pedido (muda a cada pedido)", "texto", "FK customers", ST_CRM, P, CONF, JUN,
        "usado só para buscar customer_unique_id e UF", "chave técnica; não identifica a pessoa entre pedidos"),
    ("orders", "order_status"): ("status final do pedido", "categórico", "delivered, shipped, canceled, unavailable, invoiced, processing, created, approved",
        ST_LOG, NP, INT, VAZ, "filtra população (só delivered) e é removido", "status final só é conhecido depois; usar como feature revelaria o desfecho"),
    ("orders", "order_purchase_timestamp"): ("data e hora da compra", "datetime", f"{C.INICIO_JANELA[:10]} a {C.FIM_JANELA[:10]}", ST_LOG, P, CONF, ENT,
        "vira o prazo prometido (com a data estimada); data/hora exata, mês e dia da semana não entram no modelo",
        "momento da decisão; hora exata + UF é quase-identificador, e mês/dia pioraram a previsão de meses futuros (validação temporal)"),
    ("orders", "order_approved_at"): ("data e hora da aprovação do pagamento", "datetime", ">= compra", ST_FIN, NP, INT, VAZ,
        "removida", "decisão é no momento da compra; aprovação chega depois (mediana 20 min, p90 ~35 h no boleto)"),
    ("orders", "order_delivered_carrier_date"): ("data de entrega à transportadora", "datetime", ">= compra", ST_LOG, NP, INT, VAZ,
        "removida", "acontece depois da compra e um envio tardio praticamente determina o atraso"),
    ("orders", "order_delivered_customer_date"): ("data real de entrega ao cliente", "datetime", ">= compra", ST_LOG, NP, INT, ALVO,
        "usada só para calcular o alvo; removida das features", "É o próprio desfecho: usar como feature = vazamento total"),
    ("orders", "order_estimated_delivery_date"): ("data de entrega prometida ao cliente", "data", "> compra", ST_LOG, NP, INT, ENT,
        "vira prazo_prometido_dias", "é mostrada ao cliente no checkout, portanto conhecida no momento da compra"),
    # ---------------------------------------------------------------- order_items
    ("order_items", "order_id"): ("pedido do item", "texto", "FK orders", ST_LOG, P, CONF, JUN, "agregação por pedido", ""),
    ("order_items", "order_item_id"): ("número sequencial do item no pedido (1 linha = 1 unidade)", "inteiro", ">= 1", ST_LOG, NP, INT, AGG,
        "contado -> qtd_itens", "quantidade influencia separação e transporte"),
    ("order_items", "product_id"): ("produto", "texto", "FK products", ST_CAT, NP, INT, AGG,
        "contado -> qtd_produtos_distintos; liga a categoria/peso", "não é pessoal; o id em si não entra no modelo (alta cardinalidade, não generaliza)"),
    ("order_items", "seller_id"): ("vendedor do item", "texto", "FK sellers", ST_LOG, P, CONF, PSEUD,
        "HMAC -> vendedor_id (do item principal); contado -> qtd_vendedores", "vendedor pode ser pessoa física/MEI: tratado como dado pessoal"),
    ("order_items", "shipping_limit_date"): ("prazo para o vendedor postar o item", "datetime", "> compra", ST_LOG, NP, INT, VAZ,
        "removida", "é calculado a partir da APROVAÇÃO (aprovação + N dias), que não é conhecida na compra"),
    ("order_items", "price"): ("preço do item", "decimal (R$)", "> 0", ST_FIN, NP, INT, AGG, "somado -> valor_produtos", "valor do pedido"),
    ("order_items", "freight_value"): ("frete do item", "decimal (R$)", ">= 0", ST_FIN, NP, INT, AGG, "somado -> valor_frete",
        "frete alto indica distância/peso; conhecido no checkout"),
    # ---------------------------------------------------------------- order_payments
    ("order_payments", "order_id"): ("pedido", "texto", "FK orders", ST_FIN, P, CONF, JUN, "agregação por pedido", ""),
    ("order_payments", "payment_sequential"): ("sequência do pagamento no pedido", "inteiro", ">= 1", ST_FIN, NP, INT, AGG, "contado -> qtd_pagamentos", ""),
    ("order_payments", "payment_type"): ("meio de pagamento", "categórico", ", ".join(C.TIPOS_PAGAMENTO_VALIDOS), ST_FIN, NP, INT, AGG,
        "tipo com maior valor -> tipo_pagamento; not_defined -> nulo", "boleto atrasa a aprovação e, portanto, o início do envio"),
    ("order_payments", "payment_installments"): ("número de parcelas", "inteiro", "1 a 24", ST_FIN, NP, INT, AGG, "máximo -> parcelas; 0 -> 1", ""),
    ("order_payments", "payment_value"): ("valor pago naquela linha", "decimal (R$)", "> 0", ST_FIN, NP, INT, AUX,
        "somado -> valor_pago (só para a regra CON-05)", "redundante com produtos + frete; não entra no modelo"),
    # ---------------------------------------------------------------- order_reviews
    ("order_reviews", "review_id"): ("id da avaliação (NÃO é único)", "texto", "-", ST_CRM, P, CONF, VAZ, "tabela inteira removida", "posterior à entrega"),
    ("order_reviews", "order_id"): ("pedido avaliado", "texto", "FK orders", ST_CRM, P, CONF, VAZ, "tabela inteira removida", ""),
    ("order_reviews", "review_score"): ("nota de 1 a 5", "inteiro", "1-5", ST_CRM, P, CONF, VAZ, "removida",
        "é consequência do atraso (vem depois da entrega): usar seria prever o passado"),
    ("order_reviews", "review_comment_title"): ("título do comentário", "texto livre", "-", ST_CRM, P, REST, VAZ, "removida", "posterior e pode conter dado pessoal"),
    ("order_reviews", "review_comment_message"): ("comentário livre do cliente", "texto livre", "-", ST_CRM, PS, REST, VAZ, "removida",
        "texto livre pode revelar nome, telefone, endereço e até dado sensível (ex.: saúde); posterior à entrega"),
    ("order_reviews", "review_creation_date"): ("data de envio da pesquisa", "datetime", "-", ST_CRM, NP, INT, VAZ, "removida", "posterior"),
    ("order_reviews", "review_answer_timestamp"): ("data da resposta", "datetime", "-", ST_CRM, P, CONF, VAZ, "removida",
        "posterior; usada apenas para escolher a avaliação mais recente na junção bruta"),
    # ---------------------------------------------------------------- customers
    ("customers", "customer_id"): ("id do cliente no pedido", "texto", "único", ST_CRM, P, CONF, JUN, "descartada após junção", ""),
    ("customers", "customer_unique_id"): ("identificador da PESSOA cliente", "texto", "-", ST_CRM, P, REST, PSEUD,
        "HMAC-SHA256 com salt -> cliente_id", "identifica a pessoa entre compras; guardado só pseudonimizado para permitir contagens por cliente sem expor o id"),
    ("customers", "customer_zip_code_prefix"): ("5 primeiros dígitos do CEP do cliente", "texto", "5 dígitos", ST_CRM, P, REST, MIN,
        "removida (generalizada para UF/região)", "CEP + cidade localiza a residência em áreas pequenas; a UF já carrega a informação logística"),
    ("customers", "customer_city"): ("cidade do cliente", "texto", "-", ST_CRM, P, CONF, MIN, "removida",
        "quase-identificador em municípios pequenos; grafias inconsistentes"),
    ("customers", "customer_state"): ("UF do cliente", "categórico", "27 UFs", ST_CRM, P, CONF, FEAT,
        "mantida -> uf_cliente; gera regiao_cliente e distância", "generalização suficiente para logística; sozinha não identifica ninguém"),
    # ---------------------------------------------------------------- sellers
    ("sellers", "seller_id"): ("id do vendedor", "texto", "único", ST_LOG, P, CONF, PSEUD, "HMAC -> vendedor_id", "vendedor pode ser pessoa física"),
    ("sellers", "seller_zip_code_prefix"): ("prefixo do CEP do vendedor", "texto", "5 dígitos", ST_LOG, P, REST, MIN, "removida",
        "vendedor MEI costuma operar no endereço residencial"),
    ("sellers", "seller_city"): ("cidade do vendedor", "texto", "-", ST_LOG, P, CONF, MIN, "removida", "idem"),
    ("sellers", "seller_state"): ("UF do vendedor", "categórico", "27 UFs", ST_LOG, NP, INT, FEAT,
        "mantida (vendedor do item mais caro) -> uf_vendedor", "origem do envio é determinante para o prazo"),
    # ---------------------------------------------------------------- products
    ("products", "product_id"): ("id do produto", "texto", "único", ST_CAT, NP, INT, JUN, "descartada após junção", ""),
    ("products", "product_category_name"): ("categoria (português)", "categórico", "74 categorias + sem_categoria", ST_CAT, NP, PUB, FEAT,
        "categoria do item mais caro -> categoria_principal; nulo -> sem_categoria", "categorias diferentes têm logística diferente (volumosos, frágeis)"),
    ("products", "product_name_lenght"): ("nº de caracteres do nome do produto", "inteiro", ">= 0", ST_CAT, NP, INT, MIN, "não usada",
        "sem relação plausível com o atraso da entrega (necessidade)"),
    ("products", "product_description_lenght"): ("nº de caracteres da descrição", "inteiro", ">= 0", ST_CAT, NP, INT, MIN, "não usada", "idem"),
    ("products", "product_photos_qty"): ("nº de fotos do anúncio", "inteiro", ">= 0", ST_CAT, NP, INT, MIN, "não usada", "idem"),
    ("products", "product_weight_g"): ("peso do produto (g)", "inteiro", "> 0", ST_CAT, NP, INT, AGG, "somado -> peso_total_g; 0 -> nulo", "peso define modal e custo de transporte"),
    ("products", "product_length_cm"): ("comprimento (cm)", "inteiro", "> 0", ST_CAT, NP, INT, AGG, "c x a x l somado -> volume_total_cm3", ""),
    ("products", "product_height_cm"): ("altura (cm)", "inteiro", "> 0", ST_CAT, NP, INT, AGG, "idem", ""),
    ("products", "product_width_cm"): ("largura (cm)", "inteiro", "> 0", ST_CAT, NP, INT, AGG, "idem", ""),
    # ---------------------------------------------------------------- geolocation
    ("geolocation", "geolocation_zip_code_prefix"): ("prefixo de CEP", "texto", "5 dígitos", ST_LOG, P, REST, MIN,
        "não usada", "vários pares lat/long por prefixo; ligado a cliente vira localização"),
    ("geolocation", "geolocation_lat"): ("latitude", "decimal", "-33,8 a 5,3", ST_LOG, P, REST, AUX,
        "mediana por UF -> centroides_uf.json; ponto individual descartado", "lat/long é localização precisa (quase-identificador forte)"),
    ("geolocation", "geolocation_lng"): ("longitude", "decimal", "-74,0 a -34,7", ST_LOG, P, REST, AUX, "idem", "idem"),
    ("geolocation", "geolocation_city"): ("cidade", "texto", "-", ST_LOG, P, CONF, MIN, "não usada", "grafias inconsistentes (niteroi/niterói)"),
    ("geolocation", "geolocation_state"): ("UF", "categórico", "27 UFs", ST_LOG, NP, PUB, AUX, "agrupa o centroide", ""),
    # ---------------------------------------------------------------- category translation
    ("category_translation", "product_category_name"): ("categoria em português", "texto", "-", ST_CAT, NP, PUB, AUX, "catálogo", ""),
    ("category_translation", "product_category_name_english"): ("categoria em inglês", "texto", "-", ST_CAT, NP, PUB, AUX,
        "catálogo; 2 traduções completadas manualmente", ""),
}

# Colunas criadas pela junção (pedidos_tratados) e pelo Pipeline
CRIADAS = {
    "pedido_id": ("pedido pseudonimizado (prefixo P)", "texto (16 hex)", "único", ST_DS, P, CONF, PSEUD, "HMAC-SHA256(salt, order_id)", "rastreabilidade sem ID original"),
    "cliente_id": ("cliente pseudonimizado (prefixo C)", "texto (16 hex)", "-", ST_DS, P, CONF, PSEUD, "HMAC-SHA256(salt, customer_unique_id)", "não entra no modelo (evita o modelo 'conhecer' pessoas)"),
    "vendedor_id": ("vendedor do item principal pseudonimizado (prefixo V)", "texto (16 hex)", "-", ST_DS, P, CONF, PSEUD, "HMAC", "idem"),
    "uf_cliente": ("UF do cliente", "categórico", "27 UFs", ST_CRM, P, CONF, FEAT, "-", "ver customers.customer_state"),
    "uf_vendedor": ("UF do vendedor do item mais caro", "categórico", "27 UFs", ST_LOG, NP, INT, FEAT, "-", "ver sellers.seller_state"),
    "data_compra": ("data e hora da compra", "datetime", "janela do modelo", ST_LOG, P, CONF, ENT, "-", "ver orders"),
    "data_estimada_entrega": ("data prometida", "data", "> data_compra", ST_LOG, NP, INT, ENT, "-", "ver orders"),
    "categoria_principal": ("categoria do item mais caro", "categórico", "catálogo", ST_CAT, NP, PUB, FEAT, "nulo -> sem_categoria", ""),
    "qtd_itens": ("unidades no pedido", "inteiro", "1-50", ST_LOG, NP, INT, FEAT, "-", ""),
    "qtd_produtos_distintos": ("produtos diferentes no pedido", "inteiro", ">= 1", ST_LOG, NP, INT, AUX, "-", "redundante com qtd_itens (correlação alta); fora do modelo para simplificar a entrada"),
    "qtd_vendedores": ("vendedores distintos no pedido", "inteiro", "1..qtd_itens", ST_LOG, NP, INT, FEAT, "-", "mais vendedores = mais envios a coordenar"),
    "valor_produtos": ("soma dos preços", "decimal (R$)", "> 0", ST_FIN, NP, INT, FEAT, "-", ""),
    "valor_frete": ("soma dos fretes", "decimal (R$)", ">= 0", ST_FIN, NP, INT, FEAT, "-", ""),
    "peso_total_g": ("peso somado dos itens", "decimal (g)", "> 0", ST_CAT, NP, INT, FEAT, "nulo imputado pela mediana", ""),
    "volume_total_cm3": ("volume somado dos itens", "decimal (cm³)", "> 0", ST_CAT, NP, INT, FEAT, "nulo imputado pela mediana", ""),
    "tipo_pagamento": ("meio de pagamento principal", "categórico", ", ".join(C.TIPOS_PAGAMENTO_VALIDOS), ST_FIN, NP, INT, FEAT, "nulo imputado pela moda", ""),
    "parcelas": ("parcelas (1 se não for cartão de crédito)", "inteiro", "1-24", ST_FIN, NP, INT, FEAT, "0 -> 1", ""),
    "valor_pago": ("soma dos pagamentos", "decimal (R$)", "> 0", ST_FIN, NP, INT, AUX, "-", "só para a regra CON-05"),
    "qtd_pagamentos": ("linhas de pagamento", "inteiro", ">= 1", ST_FIN, NP, INT, AUX, "-", ""),
    "pos_prazo_postagem_vendedor": ("shipping_limit_date máximo", "datetime", "-", ST_LOG, NP, INT, VAZ, "removida no treino", "derivado da aprovação"),
    "pos_status": ("status final", "categórico", "delivered", ST_LOG, NP, INT, VAZ, "removida no treino", ""),
    "pos_data_aprovacao": ("aprovação", "datetime", "-", ST_FIN, NP, INT, VAZ, "removida no treino", ""),
    "pos_data_envio_transportadora": ("envio à transportadora", "datetime", "-", ST_LOG, NP, INT, VAZ, "removida no treino", ""),
    "pos_data_entrega_cliente": ("entrega real", "datetime", "-", ST_LOG, NP, INT, ALVO, "removida no treino", "só para o alvo e análise de erros"),
    C.ALVO: ("1 = entregue em dia posterior à data prometida", "binário", "0, 1", ST_DS, NP, INT, "alvo", "data(entrega) > data(estimada)", "variante B"),
}


def _pct_faltantes_derivadas(tratados: pd.DataFrame) -> dict[str, float]:
    cent = json.loads((C.DATA_PROCESSED / "centroides_uf.json").read_text(encoding="utf-8"))["centroides"]
    der = DerivarFeatures(cent).transform(tratados)
    return {c: round(100 * der[c].isna().mean(), 3) for c in DESCRICOES_DERIVADAS}


def gerar() -> pd.DataFrame:
    t = carregar_brutos()
    tratados = pd.read_parquet(C.DATA_PROCESSED / "pedidos_tratados.parquet")
    cols = ["descricao", "tipo", "valores_validos", "responsavel", "classificacao_lgpd", "confidencialidade",
            "uso", "tratamento", "justificativa"]
    linhas = []
    # Garante que nenhuma coluna bruta ficou sem documentação
    for tab, df in t.items():
        for col in df.columns:
            if (tab, col) not in BRUTAS:
                raise KeyError(f"coluna sem catálogo: {tab}.{col}")
            linhas.append({"coluna": col, "origem": f"{C.ARQUIVOS_RAW[tab]}", "nivel": "bruta",
                           "pct_faltantes": round(100 * df[col].isna().mean(), 3),
                           **dict(zip(cols, BRUTAS[(tab, col)]))})
    for col in tratados.columns:
        if col not in CRIADAS:
            raise KeyError(f"coluna sem catálogo: pedidos_tratados.{col}")
        linhas.append({"coluna": col, "origem": "pedidos_tratados (prepare_data.py)", "nivel": "pedido",
                       "pct_faltantes": round(100 * tratados[col].isna().mean(), 3), **dict(zip(cols, CRIADAS[col]))})
    falt = _pct_faltantes_derivadas(tratados)
    for col, desc in DESCRICOES_DERIVADAS.items():
        tipo = "categórico" if col in ("dia_semana_compra", "mes_compra", "regiao_cliente", "regiao_vendedor") else "numérico"
        lgpd = P if col == "regiao_cliente" else NP
        fora = col in FEATURES_FORA_DO_MODELO
        linhas.append({"coluna": col, "origem": "Pipeline (ml/olist_features.py)", "nivel": "derivada",
                       "pct_faltantes": falt[col], "descricao": desc, "tipo": tipo, "valores_validos": "-",
                       "responsavel": ST_DS, "classificacao_lgpd": lgpd, "confidencialidade": INT,
                       "uso": "derivada — fora do modelo" if fora else DER,
                       "tratamento": "calculada a partir das colunas de entrada",
                       "justificativa": ("removida do modelo: a validação temporal mostrou que faz o modelo decorar meses específicos "
                                         "e piora a previsão do futuro (ml/validacao_temporal.py)") if fora
                       else "generalização/derivação permitida no momento da compra"})
    return pd.DataFrame(linhas)


def main() -> None:
    cat = gerar()
    ordem = ["coluna", "origem", "nivel", "descricao", "tipo", "valores_validos", "responsavel", "pct_faltantes",
             "classificacao_lgpd", "confidencialidade", "uso", "tratamento", "justificativa"]
    cat = cat[ordem]
    cat.to_csv(C.DOCS / "catalogo_dados.csv", index=False, encoding="utf-8-sig")  # BOM: abre certo no Excel

    def tab(df, cols):
        out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
        out += ["| " + " | ".join(str(r[c]).replace("|", "/") for c in cols) + " |" for _, r in df.iterrows()]
        return "\n".join(out)

    resumo = cat.groupby(["nivel", "classificacao_lgpd"]).size().unstack(fill_value=0)
    md = [
        "# Catálogo e dicionário de dados",
        "",
        f"> Gerado por `ml/catalogo.py` a partir dos dados reais (versão `{C.VERSAO_DADOS}`). "
        "O mesmo conteúdo está em `docs/catalogo_dados.csv`. `pct_faltantes` é calculado no código: "
        "colunas brutas sobre a tabela original; colunas de pedido/derivadas sobre a base tratada.",
        "",
        "## Resumo da classificação LGPD por nível",
        "",
        tab(resumo.reset_index(), ["nivel"] + list(resumo.columns)),
        "",
        "## Dicionário completo",
        "",
        tab(cat, ["coluna", "origem", "descricao", "tipo", "valores_validos", "responsavel", "pct_faltantes"]),
        "",
        "## Classificação, uso e tratamento",
        "",
        tab(cat, ["coluna", "origem", "classificacao_lgpd", "confidencialidade", "uso", "tratamento", "justificativa"]),
        "",
    ]
    (C.DOCS / "catalogo_dados.md").write_text("\n".join(md), encoding="utf-8")
    print(f"{len(cat)} colunas catalogadas")
    print(cat.groupby(["uso"]).size().to_string())


if __name__ == "__main__":
    main()
