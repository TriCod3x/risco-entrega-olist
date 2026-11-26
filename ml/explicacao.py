"""Explicação LOCAL de uma predição em linguagem simples ("principais fatores").

Método — contribuição por substituição (oclusão), agnóstico ao modelo:
  1. calcula a probabilidade do pedido como ele é;
  2. para cada GRUPO de features (ex.: "prazo prometido"), troca só aquele grupo pelo valor
     "típico" do treino (mediana para números, moda para categorias) e recalcula;
  3. contribuição = prob(real) - prob(com o grupo típico).
     Positiva  -> aquele fator AUMENTA o risco em relação a um pedido típico  (+)
     Negativa  -> aquele fator DIMINUI o risco                                  (-)

Por que este método no serviço (e SHAP no notebook 04):
  - funciona com qualquer modelo do Pipeline e não exige a biblioteca shap no container;
  - custa 1 predição em lote (1 linha original + 1 por grupo), alguns milissegundos;
  - o notebook 04 compara com SHAP e mostra que os fatores principais coincidem.
Agrupamos features derivadas da mesma informação (ex.: UF e região do cliente) para que o
usuário receba "cliente em AL (Nordeste)" e não dois fatores quase iguais.

Este arquivo é copiado para o model-service (mesmo nome de módulo).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro",
         "outubro", "novembro", "dezembro"]
DIAS = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo"]
PAGAMENTOS = {"credit_card": "cartão de crédito", "boleto": "boleto", "voucher": "voucher", "debit_card": "cartão de débito"}


def _f(v, fmt="{:.0f}"):
    try:
        return fmt.format(float(v))
    except (TypeError, ValueError):
        return "não informado"


def _brl(v):
    return "R$ " + _f(v, "{:,.2f}").replace(",", "X").replace(".", ",").replace("X", ".")


# grupo -> (colunas do DataFrame derivado, função que descreve o valor do pedido)
GRUPOS = {
    "prazo": (["prazo_prometido_dias"], lambda r: f"prazo de entrega prometido de {_f(r['prazo_prometido_dias'])} dias"),
    "distancia": (["distancia_uf_km", "mesma_uf"], lambda r: "vendedor e cliente na mesma UF" if r["mesma_uf"] == 1
                  else f"vendedor e cliente em UFs diferentes (~{_f(r['distancia_uf_km'])} km)"),
    "local_cliente": (["uf_cliente", "regiao_cliente"], lambda r: f"cliente em {r['uf_cliente']} ({r['regiao_cliente']})"),
    "local_vendedor": (["uf_vendedor", "regiao_vendedor"], lambda r: f"vendedor em {r['uf_vendedor']} ({r['regiao_vendedor']})"),
    "categoria": (["categoria_principal"], lambda r: f"categoria {str(r['categoria_principal']).replace('_', ' ')}"),
    "itens": (["qtd_itens"], lambda r: f"{_f(r['qtd_itens'])} item(ns) no pedido"),
    "vendedores": (["qtd_vendedores"], lambda r: f"{_f(r['qtd_vendedores'])} vendedor(es) no pedido"),
    "valor": (["valor_produtos"], lambda r: f"valor dos produtos de {_brl(r['valor_produtos'])}"),
    "frete": (["valor_frete", "frete_sobre_valor"], lambda r: f"frete de {_brl(r['valor_frete'])} "
              f"({_f(100 * r['frete_sobre_valor'] if pd.notna(r['frete_sobre_valor']) else np.nan)}% do valor)"),
    "peso_volume": (["peso_total_g", "volume_total_cm3"], lambda r: f"pacote de {_f(r['peso_total_g'] / 1000, '{:.1f}')} kg"),
    "pagamento": (["tipo_pagamento", "parcelas"], lambda r: f"pagamento com {PAGAMENTOS.get(r['tipo_pagamento'], r['tipo_pagamento'])}"
                  + (f" em {_f(r['parcelas'])}x" if pd.notna(r["parcelas"]) and r["parcelas"] > 1 else "")),
}


def calcular_baseline(X_derivado: pd.DataFrame) -> dict:
    """Valor 'típico' de cada feature no TREINO (mediana/moda). Vai para o metadata.json."""
    base = {}
    for c in X_derivado.columns:
        s = X_derivado[c]
        if pd.api.types.is_numeric_dtype(s):
            base[c] = float(s.median())
        else:
            base[c] = s.mode(dropna=True).iloc[0]
    return base


def principais_fatores(pipeline, X: pd.DataFrame, baseline: dict, top: int = 3) -> list[list[dict]]:
    """Para cada linha de X (formato original), devolve os `top` fatores de maior |contribuição|.

    pipeline: Pipeline com passos 'derivar' -> 'preparar' -> 'modelo'.
    """
    derivar = pipeline.named_steps["derivar"]
    resto = pipeline[1:]
    Xd = derivar.transform(X).reset_index(drop=True)
    saida = []
    for i in range(len(Xd)):
        linha = Xd.iloc[[i]]
        lote = [linha]
        for cols, _ in GRUPOS.values():
            alt = linha.copy()
            for c in cols:
                alt[c] = baseline[c]
            lote.append(alt)
        lote = pd.concat(lote, ignore_index=True)
        p = resto.predict_proba(lote)[:, 1]
        r = linha.iloc[0]
        fatores = []
        for (nome, (_, desc)), p_alt in zip(GRUPOS.items(), p[1:]):
            contrib = float(p[0] - p_alt)
            fatores.append({
                "fator": nome,
                "descricao": desc(r),
                "direcao": "+" if contrib > 0 else "-",
                "contribuicao": round(contrib, 4),
                "texto": f"{desc(r)} ({'+' if contrib > 0 else '-'})",
            })
        fatores.sort(key=lambda f: abs(f["contribuicao"]), reverse=True)
        saida.append(fatores[:top])
    return saida
