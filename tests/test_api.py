import os
import tempfile

import pytest

os.environ["PLANOS_DB"] = os.path.join(tempfile.mkdtemp(), "teste.db")

from fastapi.testclient import TestClient  # noqa: E402

from app import bncc  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def cliente():
    with TestClient(app) as c:
        yield c


def test_codigos():
    assert bncc.interpretar_codigo("EF01LP01")["ano_inicio"] == 1
    bloco = bncc.interpretar_codigo("(EF35LP01)")
    assert (bloco["ano_inicio"], bloco["ano_fim"], bloco["origem"]) == (3, 5, "BNCC")
    ei = bncc.interpretar_codigo("EI03EO01")
    assert ei["etapa"] == "EI" and ei["componente"] == "O eu, o outro e o nós"
    assert bncc.interpretar_codigo("EF01CI01RS-1")["origem"] == "RS"
    cx = bncc.interpretar_codigo("EF01CI06RS-1CX04")
    assert cx["origem"] == "Caxias do Sul" and cx["codigo_bncc"] == "EF01CI06"
    assert bncc.interpretar_codigo("EF01CI03 RS-1,2,3")["codigo"] == "EF01CI03RS-1,2,3"
    with pytest.raises(bncc.CodigoInvalido):
        bncc.interpretar_codigo("EF01XX01")


def test_ler_texto_colado():
    texto = """Protocolos de leitura (EF01LP01) Reconhecer que textos são lidos e
escritos da esquerda para a direita e de cima
para baixo da página.
BASE NACIONAL COMUM CURRICULAR
EF01CI02CX01 Reconhecer e nomear os órgãos dos sentidos.
"""
    habs = bncc.ler_texto(texto)
    assert [h["codigo"] for h in habs] == ["EF01LP01", "EF01CI02CX01"]
    assert habs[0]["descricao"].endswith("de cima para baixo da página.")


def test_dados_iniciais_carregados(cliente):
    r = cliente.get("/api/habilidades", params={"ano": "3", "componente": "LP", "q": "fluência"})
    assert r.status_code == 200
    assert any(h["codigo"] == "EF35LP01" for h in r.json())
    r = cliente.get("/api/habilidades/EF01CI01")
    assert r.status_code == 200 and r.json()["relacionadas"]


def test_fluxo_completo(cliente):
    r = cliente.post("/api/planos/esboco", json={
        "habilidades": ["EF02LP04"], "data": "2026-12-01", "turma": "2º ano A", "ano_escolar": "2",
        "tema": "Sílabas com R", "palavras_chave": ["rato", "carro", "porta", "rua"], "salvar": True})
    assert r.status_code == 200, r.text
    plano = r.json()
    pid = plano["id"]
    assert plano["leitura"]["minutos"] == 15
    assert plano["habilidades"] == ["EF02LP04"]

    folha = cliente.get(f"/api/planos/{pid}/impressao", params={"escola": "EMEF Teste"})
    assert folha.status_code == 200 and "<table class=\"cp\">" in folha.text and "EMEF Teste" in folha.text
    assert "Sílabas com R" in cliente.get(f"/api/planos/{pid}/quadro").text

    plano["observacoes"] = "Turma animada"
    r = cliente.put(f"/api/planos/{pid}", json=plano)
    assert r.json()["observacoes"] == "Turma animada"

    r = cliente.post(f"/api/planos/{pid}/duplicar", json={"data": "2026-12-02"})
    assert r.status_code == 201

    semana = cliente.get("/api/semana", params={"dia": "2026-12-03"}).json()
    assert semana["inicio"] == "2026-11-30"
    assert semana["dias"][1]["tem_leitura"] and not semana["dias"][0]["tem_leitura"]

    cob = cliente.get("/api/relatorios/cobertura", params={"ano": "2", "componente": "LP"}).json()
    assert cob["trabalhadas"] == 1 and cob["total"] > 10

    assert len(cliente.get("/api/leitura-diaria", params={"de": "2026-12-01", "ate": "2026-12-31"}).json()) == 2
    assert cliente.delete(f"/api/planos/{pid}").status_code == 204
    assert cliente.get(f"/api/planos/{pid}").status_code == 404


def test_educacao_infantil(cliente):
    r = cliente.post("/api/planos/esboco", json={
        "habilidades": ["EI03EO01"], "data": "2026-12-01", "turma": "Pré B", "ano_escolar": "EI03", "tema": "Amizade"})
    plano = r.json()
    assert plano["leitura"]["minutos"] == 10
    assert plano["atividade_quadro"]["caixa_alta"] is True


def test_importar_texto_e_validacao(cliente):
    r = cliente.post("/api/bncc/importar-texto", json={"texto": "(EF05MA99) Habilidade inventada para teste."})
    assert r.json()["gravadas"] == 1
    r = cliente.post("/api/planos", json={"data": "2026-12-01", "turma": "x", "ano_escolar": "5",
                                          "componente": "MA", "titulo": "t", "habilidades": ["ABC"]})
    assert r.status_code == 422
