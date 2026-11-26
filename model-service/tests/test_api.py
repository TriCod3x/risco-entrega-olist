"""Testes do model-service:  cd model-service && python -m pytest -q"""
import pytest
from fastapi.testclient import TestClient

from app.main import app

VALIDO = {
    "data_compra": "2018-05-10T14:30:00", "data_estimada_entrega": "2018-05-30",
    "uf_cliente": "BA", "uf_vendedor": "SP", "categoria_principal": "cama_mesa_banho",
    "qtd_itens": 1, "qtd_vendedores": 1, "valor_produtos": 89.9, "valor_frete": 22.5,
    "peso_total_g": 1200, "volume_total_cm3": 8000, "tipo_pagamento": "credit_card", "parcelas": 3,
}


@pytest.fixture(scope="module")
def cliente():
    with TestClient(app) as c:
        yield c


def regras(resp):
    return {c["regra"] for c in resp.json()["campos"]}


def test_health(cliente):
    r = cliente.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_model_info(cliente):
    r = cliente.get("/model-info")
    assert r.status_code == 200
    m = r.json()
    for chave in ["versao_modelo", "limiar", "corte_alto", "faixas", "features_entrada", "metricas_teste"]:
        assert chave in m
    assert "baseline_explicacao" not in m


def test_predict_sucesso(cliente):
    r = cliente.post("/predict", json=VALIDO)
    assert r.status_code == 200, r.text
    b = r.json()
    assert 0 <= b["probabilidade"] <= 1
    assert b["classe"] in (0, 1)
    assert b["faixa_risco"] in ("baixo", "medio", "alto")
    assert len(b["principais_fatores"]) == 3
    assert all(f["direcao"] in "+-" and f["texto"] for f in b["principais_fatores"])
    assert b["versao_modelo"].startswith("modelo-v")


def test_predict_deterministico(cliente):
    a = cliente.post("/predict", json=VALIDO).json()
    b = cliente.post("/predict", json=VALIDO).json()
    assert a == b


def test_faixa_coerente_com_limiares(cliente):
    meta = cliente.get("/model-info").json()
    b = cliente.post("/predict", json=VALIDO).json()
    p = b["probabilidade"]
    esperado = "alto" if p >= meta["corte_alto"] else "medio" if p >= meta["limiar"] else "baixo"
    assert b["faixa_risco"] == esperado
    assert b["classe"] == int(p >= meta["limiar"])


@pytest.mark.parametrize("campo,valor,regra", [
    ("uf_cliente", "XX", "ACU-04"),
    ("uf_vendedor", "ZZ", "ACU-05"),
    ("categoria_principal", "nao_existe", "ACU-09"),
    ("tipo_pagamento", "pix", "ACU-08"),
    ("parcelas", 30, "ACU-03"),
    ("valor_produtos", 0, "ACU-01"),
    ("valor_produtos", 99999, "ACU-11"),
    ("valor_frete", -1, "ACU-02"),
    ("peso_total_g", 0, "ACU-06"),
    ("volume_total_cm3", 0, "ACU-07"),
    ("qtd_itens", 0, "ACU-10"),
    ("data_estimada_entrega", "2018-05-01", "CON-01"),
    ("data_estimada_entrega", "2019-05-01", "CON-02"),
    ("qtd_vendedores", 2, "CON-03"),
    ("data_compra", "2099-01-01T00:00:00", "TEM-02"),
])
def test_regras_de_qualidade(cliente, campo, valor, regra):
    r = cliente.post("/predict", json={**VALIDO, campo: valor})
    assert r.status_code == 422
    assert regra in regras(r)
    corpo = r.json()
    assert set(corpo) == {"timestamp", "status", "erro", "mensagem", "campos"}


def test_parcelamento_so_no_credito(cliente):
    r = cliente.post("/predict", json={**VALIDO, "tipo_pagamento": "boleto", "parcelas": 3})
    assert r.status_code == 422 and "CON-04" in regras(r)


def test_campo_obrigatorio_e_tipo(cliente):
    sem = {k: v for k, v in VALIDO.items() if k != "uf_cliente"}
    assert cliente.post("/predict", json=sem).status_code == 422
    assert cliente.post("/predict", json={**VALIDO, "qtd_itens": "muitos"}).status_code == 422


def test_campo_extra_rejeitado(cliente):
    """Nenhuma coluna pós-compra pode entrar pela API (barreira contra vazamento)."""
    r = cliente.post("/predict", json={**VALIDO, "data_entrega_real": "2018-06-10"})
    assert r.status_code == 422


def test_token_de_servico(cliente, monkeypatch):
    monkeypatch.setenv("MODEL_SERVICE_TOKEN", "segredo-teste")
    assert cliente.post("/predict", json=VALIDO).status_code == 401
    assert cliente.post("/predict", json=VALIDO, headers={"X-Service-Token": "errado"}).status_code == 401
    assert cliente.post("/predict", json=VALIDO, headers={"X-Service-Token": "segredo-teste"}).status_code == 200
    assert cliente.get("/health").status_code == 200  # healthcheck não exige token
