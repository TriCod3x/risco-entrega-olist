"""Features derivadas — usadas DENTRO do Pipeline do scikit-learn.

Por que um módulo separado: o Pipeline salvo em model.joblib guarda uma referência a esta
classe (`olist_features.DerivarFeatures`). O model-service precisa importar o mesmo módulo
para carregar o modelo; por isso o Dockerfile do model-service copia este arquivo.

O transformador recebe o pedido no FORMATO ORIGINAL (o mesmo que a API recebe) e acrescenta
colunas calculadas. Assim o back-end nunca precisa saber como as features são construídas:
ele manda "data da compra, data estimada, UFs, valores..." e o Pipeline faz o resto.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin

# Colunas que a API recebe (formato original). Ordem = ordem do input_schema.json.
COLUNAS_ENTRADA = [
    "data_compra", "data_estimada_entrega", "uf_cliente", "uf_vendedor", "categoria_principal",
    "qtd_itens", "qtd_vendedores", "valor_produtos", "valor_frete", "peso_total_g", "volume_total_cm3",
    "tipo_pagamento", "parcelas",
]

NUMERICAS_ENTRADA = ["qtd_itens", "qtd_vendedores", "valor_produtos", "valor_frete", "peso_total_g",
                     "volume_total_cm3", "parcelas"]
CATEGORICAS_ENTRADA = ["uf_cliente", "uf_vendedor", "categoria_principal", "tipo_pagamento"]

# O que entra no ColumnTransformer (depois da derivação)
FEATURES_NUMERICAS = NUMERICAS_ENTRADA + ["prazo_prometido_dias", "distancia_uf_km", "frete_sobre_valor", "mesma_uf"]
FEATURES_CATEGORICAS = CATEGORICAS_ENTRADA + ["regiao_cliente", "regiao_vendedor"]
# Derivadas, mas FORA do modelo: a validação temporal (ml/validacao_temporal.py) mostrou que mês e
# dia da semana fazem o modelo "decorar" eventos de meses específicos do passado (ex.: pico de
# fev–mar/2018) e PIORAM a previsão de meses futuros. Ficam calculadas só para análise.
FEATURES_FORA_DO_MODELO = ["mes_compra", "dia_semana_compra"]

REGIOES = {
    "Norte": ["AC", "AP", "AM", "PA", "RO", "RR", "TO"],
    "Nordeste": ["AL", "BA", "CE", "MA", "PB", "PE", "PI", "RN", "SE"],
    "Centro-Oeste": ["DF", "GO", "MT", "MS"],
    "Sudeste": ["ES", "MG", "RJ", "SP"],
    "Sul": ["PR", "RS", "SC"],
}
UF_PARA_REGIAO = {uf: reg for reg, ufs in REGIOES.items() for uf in ufs}

# Descrições em linguagem simples (usadas no catálogo e na explicação de cada predição).
DESCRICOES_DERIVADAS = {
    "prazo_prometido_dias": "prazo de entrega prometido ao cliente, em dias (data estimada - data da compra)",
    "dia_semana_compra": "dia da semana da compra (0 = segunda ... 6 = domingo)",
    "mes_compra": "mês da compra (1-12): captura sazonalidade (Black Friday, Natal, Carnaval)",
    "mesma_uf": "1 se cliente e vendedor estão na mesma UF",
    "regiao_cliente": "região do Brasil do cliente (generalização da UF)",
    "regiao_vendedor": "região do Brasil do vendedor",
    "distancia_uf_km": "distância aproximada (km) entre o centro da UF do vendedor e o da UF do cliente",
    "frete_sobre_valor": "frete dividido pelo valor dos produtos",
}


def _haversine_km(lat1, lng1, lat2, lng2):
    r = 6371.0
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dphi, dl = p2 - p1, np.radians(lng2 - lng1)
    a = np.sin(dphi / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    return 2 * r * np.arcsin(np.sqrt(a))


class DerivarFeatures(BaseEstimator, TransformerMixin):
    """Recebe o DataFrame no formato original e devolve original + derivadas.

    centroides: {UF: [lat, lng]} calculado a partir do geolocation (prepare_data.py). Fica
    gravado dentro do Pipeline: o modelo salvo não depende de nenhum arquivo externo.
    """

    def __init__(self, centroides: dict | None = None):
        self.centroides = centroides

    def fit(self, X, y=None):
        return self

    def transform(self, X):
        # Só as colunas de entrada: qualquer coluna extra (ex.: pos_data_entrega_cliente) é
        # descartada aqui — mais uma barreira contra vazamento acidental.
        df = pd.DataFrame(X)[COLUNAS_ENTRADA].copy()
        # Tipos estáveis: numérico -> float (NaN), categórico -> object (np.nan). Assim o Pipeline
        # se comporta igual com o parquet do treino (Int64/str do pandas) e com o JSON da API.
        for c in NUMERICAS_ENTRADA:
            df[c] = pd.to_numeric(df[c], errors="coerce").astype(float)
        for c in CATEGORICAS_ENTRADA:
            df[c] = df[c].astype(object).where(df[c].notna(), np.nan)
        compra = pd.to_datetime(df["data_compra"])
        estimada = pd.to_datetime(df["data_estimada_entrega"])
        df["prazo_prometido_dias"] = (estimada - compra).dt.total_seconds() / 86400
        df["dia_semana_compra"] = compra.dt.day_of_week.astype(object).map(lambda v: str(int(v)) if pd.notna(v) else np.nan)
        df["mes_compra"] = compra.dt.month.astype(object).map(lambda v: str(int(v)) if pd.notna(v) else np.nan)
        df["mesma_uf"] = (df["uf_cliente"] == df["uf_vendedor"]).astype(float)
        df["regiao_cliente"] = df["uf_cliente"].map(UF_PARA_REGIAO).astype(object)
        df["regiao_vendedor"] = df["uf_vendedor"].map(UF_PARA_REGIAO).astype(object)
        cent = self.centroides or {}
        lat_c = df["uf_cliente"].map(lambda u: cent.get(u, [math.nan, math.nan])[0]).astype(float)
        lng_c = df["uf_cliente"].map(lambda u: cent.get(u, [math.nan, math.nan])[1]).astype(float)
        lat_v = df["uf_vendedor"].map(lambda u: cent.get(u, [math.nan, math.nan])[0]).astype(float)
        lng_v = df["uf_vendedor"].map(lambda u: cent.get(u, [math.nan, math.nan])[1]).astype(float)
        df["distancia_uf_km"] = _haversine_km(lat_v, lng_v, lat_c, lng_c)
        valor = pd.to_numeric(df["valor_produtos"], errors="coerce")
        df["frete_sobre_valor"] = pd.to_numeric(df["valor_frete"], errors="coerce") / valor.where(valor > 0)
        # As datas cruas não entram no modelo (data exata + UF é quase-identificador e o modelo
        # não deve "decorar" datas); só as derivadas acima.
        return df.drop(columns=["data_compra", "data_estimada_entrega"])

    def get_feature_names_out(self, input_features=None):
        base = [c for c in COLUNAS_ENTRADA if c not in ("data_compra", "data_estimada_entrega")]
        return np.array(base + list(DESCRICOES_DERIVADAS))
