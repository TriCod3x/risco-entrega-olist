"""Configuração central do pipeline de dados e do modelo (Variante B: atraso na entrega).

Tudo o que é "constante de domínio" (UFs válidas, regiões, limites das regras de
qualidade, janela temporal) fica aqui para que prepare_data.py, quality_rules.py,
train.py e o input_schema.json usem exatamente os mesmos valores.
"""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parents[1]
DATA_RAW = RAIZ / "data" / "raw"
DATA_PROCESSED = RAIZ / "data" / "processed"
REPORTS = RAIZ / "reports"
DOCS = RAIZ / "docs"
MODEL_DIR = RAIZ / "model-service" / "artifacts"

load_dotenv(RAIZ / ".env")

# Versão do conjunto de dados tratado. Sobe sempre que a lógica de prepare_data mudar
# (aparece na linhagem e no metadata.json do modelo).
VERSAO_DADOS = "dados-v1.0.0"

ARQUIVOS_RAW = {
    "orders": "olist_orders_dataset.csv",
    "order_items": "olist_order_items_dataset.csv",
    "order_payments": "olist_order_payments_dataset.csv",
    "order_reviews": "olist_order_reviews_dataset.csv",
    "customers": "olist_customers_dataset.csv",
    "sellers": "olist_sellers_dataset.csv",
    "products": "olist_products_dataset.csv",
    "geolocation": "olist_geolocation_dataset.csv",
    "category_translation": "product_category_name_translation.csv",
}

# --- Domínios ---------------------------------------------------------------------------
REGIOES = {
    "Norte": ["AC", "AP", "AM", "PA", "RO", "RR", "TO"],
    "Nordeste": ["AL", "BA", "CE", "MA", "PB", "PE", "PI", "RN", "SE"],
    "Centro-Oeste": ["DF", "GO", "MT", "MS"],
    "Sudeste": ["ES", "MG", "RJ", "SP"],
    "Sul": ["PR", "RS", "SC"],
}
UF_PARA_REGIAO = {uf: reg for reg, ufs in REGIOES.items() for uf in ufs}
UFS_VALIDAS = sorted(UF_PARA_REGIAO)

TIPOS_PAGAMENTO_VALIDOS = ["credit_card", "boleto", "voucher", "debit_card"]

# Traduções que faltam na tabela oficial (2 categorias). Mantemos o nome em português
# como valor da feature; a tradução é só para o catálogo.
TRADUCOES_FALTANTES = {
    "pc_gamer": "pc_gamer",
    "portateis_cozinha_e_preparadores_de_alimentos": "portable_kitchen_food_processors",
}
CATEGORIA_DESCONHECIDA = "sem_categoria"

# Retângulo que contém o território brasileiro (extremos geográficos oficiais com folga
# de ~0,1°). Pontos fora dele no geolocation são erro de acurácia.
BBOX_BRASIL = {"lat_min": -33.8, "lat_max": 5.3, "lng_min": -74.0, "lng_max": -34.7}

# --- Limites das regras de qualidade (os mesmos valores vão para a API Java) -------------
LIMITES = {
    "parcelas_min": 1,
    "parcelas_max": 24,
    "qtd_itens_min": 1,
    "qtd_itens_max": 50,
    "prazo_prometido_min_dias": 1,
    "prazo_prometido_max_dias": 180,
    "valor_produtos_max": 50_000.0,
    "valor_frete_max": 5_000.0,
    "peso_total_max_g": 500_000.0,
    "volume_total_max_cm3": 10_000_000.0,
}

# --- Janela temporal usada no modelo ------------------------------------------------------
# 2016 tem meses vazios (nov/2016 sem pedidos) e set-out/2018 só tem pedidos censurados
# (ainda não entregues quando a base foi extraída). Ver docs/governanca.md, seção 3.
INICIO_JANELA = "2017-01-01"
FIM_JANELA = "2018-08-31 23:59:59"
# Divisão temporal: treino = compras até 31/03/2018; teste = abril a agosto/2018.
INICIO_TESTE = "2018-04-01"

ALVO = "atrasado"


def salt_pseudonimizacao() -> bytes:
    """Lê o salt do .env. Falha de propósito se não existir: sem salt não há
    pseudonimização segura, e um valor padrão no código seria o mesmo que não ter salt."""
    salt = os.getenv("SALT_PSEUDONIMIZACAO", "")
    if not salt or salt.startswith("troque"):
        raise RuntimeError(
            "SALT_PSEUDONIMIZACAO ausente. Copie .env.example para .env e gere um salt com\n"
            "  python -c \"import secrets;print(secrets.token_hex(32))\""
        )
    return salt.encode()
