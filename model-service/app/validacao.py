"""Validação da entrada do /predict a partir do input_schema.json.

Duas camadas:
  1. TIPOS — o modelo Pydantic `PedidoEntrada` (data é data, número é número, campo extra é erro).
  2. DOMÍNIO e REGRAS — `validar_regras()` lê o input_schema.json (gerado pelo ml/train.py a
     partir das mesmas regras de ml/quality_rules.py) e confere valores válidos, mínimos,
     máximos e as regras cruzadas (CON-01..04, TEM-02).

O back-end Java aplica as mesmas regras com Bean Validation; esta é a segunda barreira, caso
alguém chame o serviço sem passar pelo back-end (ver reports/relatorio_qualidade.md).
"""
from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field


class PedidoEntrada(BaseModel):
    """Pedido no momento da compra — formato original (o mesmo do input_schema.json)."""

    model_config = ConfigDict(extra="forbid", json_schema_extra={"example": {
        "data_compra": "2018-05-10T14:30:00", "data_estimada_entrega": "2018-05-30",
        "uf_cliente": "BA", "uf_vendedor": "SP", "categoria_principal": "cama_mesa_banho",
        "qtd_itens": 1, "qtd_vendedores": 1, "valor_produtos": 89.9, "valor_frete": 22.5,
        "peso_total_g": 1200, "volume_total_cm3": 8000, "tipo_pagamento": "credit_card", "parcelas": 3}})

    data_compra: datetime = Field(description="data e hora da compra")
    data_estimada_entrega: date = Field(description="data de entrega prometida ao cliente")
    uf_cliente: str = Field(description="UF do cliente (27 valores)")
    uf_vendedor: str = Field(description="UF do vendedor do item principal")
    categoria_principal: str = Field(description="categoria do item mais caro")
    qtd_itens: int
    qtd_vendedores: int
    valor_produtos: float
    valor_frete: float
    peso_total_g: float
    volume_total_cm3: float
    tipo_pagamento: str
    parcelas: int


# Campo -> ID da regra em ml/quality_rules.py / reports/relatorio_qualidade.md.
# (regra de domínio/mínimo, regra de máximo)
REGRA_DO_CAMPO = {
    "valor_produtos": ("ACU-01", "ACU-11"), "valor_frete": ("ACU-02", "ACU-11"), "parcelas": ("ACU-03", "ACU-03"),
    "uf_cliente": ("ACU-04", None), "uf_vendedor": ("ACU-05", None), "peso_total_g": ("ACU-06", "ACU-11"),
    "volume_total_cm3": ("ACU-07", "ACU-11"), "tipo_pagamento": ("ACU-08", None), "categoria_principal": ("ACU-09", None),
    "qtd_itens": ("ACU-10", "ACU-10"), "qtd_vendedores": ("ACU-10", "ACU-10"),
}


def validar_regras(p: PedidoEntrada, schema: dict, agora: datetime | None = None) -> list[dict]:
    """Devolve a lista de erros [{campo, mensagem, regra}] — vazia se o pedido é válido."""
    erros: list[dict] = []
    dados = p.model_dump()

    def erro(campo, msg, regra=""):
        erros.append({"campo": campo, "mensagem": msg, "regra": regra})

    for campo, spec in schema["campos"].items():
        v = dados.get(campo)
        if v is None:
            if spec.get("obrigatorio"):
                erro(campo, "campo obrigatório", "COM-01")
            continue
        r_min, r_max = REGRA_DO_CAMPO.get(campo, ("ACU", "ACU"))
        if "valores" in spec and v not in spec["valores"]:
            erro(campo, f"valor '{v}' não permitido", r_min)
        if "min" in spec and v < spec["min"]:
            erro(campo, f"deve ser >= {spec['min']}", r_min)
        if "min_exclusivo" in spec and v <= spec["min_exclusivo"]:
            erro(campo, f"deve ser > {spec['min_exclusivo']}", r_min)
        if "max" in spec and v > spec["max"]:
            erro(campo, f"deve ser <= {spec['max']}", r_max)

    # ---------------- regras cruzadas (as mesmas de quality_rules.py) ----------------
    compra = p.data_compra.replace(tzinfo=None)
    estimada = datetime.combine(p.data_estimada_entrega, datetime.min.time())
    agora = agora or datetime.now()
    if compra > agora:
        erro("data_compra", "a data da compra não pode estar no futuro", "TEM-02")
    prazo = (estimada - compra).total_seconds() / 86400
    if estimada <= compra:
        erro("data_estimada_entrega", "deve ser posterior à data da compra", "CON-01")
    else:
        lim = schema["campos"]["data_estimada_entrega"].get("regras", [])
        lo, hi = 1, 180
        for r in lim:  # "prazo entre 1 e 180 dias (CON-02)"
            if "prazo entre" in r:
                partes = [int(x) for x in r.split() if x.isdigit()]
                lo, hi = partes[0], partes[1]
        if not lo <= prazo <= hi:
            erro("data_estimada_entrega", f"prazo prometido deve ficar entre {lo} e {hi} dias (atual: {prazo:.1f})", "CON-02")
    if p.qtd_vendedores > p.qtd_itens:
        erro("qtd_vendedores", "não pode ser maior que qtd_itens", "CON-03")
    if p.parcelas > 1 and p.tipo_pagamento != "credit_card":
        erro("parcelas", "parcelamento (> 1) só é permitido no cartão de crédito", "CON-04")
    return erros
