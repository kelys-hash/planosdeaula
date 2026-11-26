"""Testes da integração com o Claude, sem chamar a API de verdade."""
import json
import os
import tempfile

os.environ.setdefault("PLANOS_DB", os.path.join(tempfile.mkdtemp(), "teste_ia.db"))

import anthropic  # noqa: E402
import httpx2  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import ia  # noqa: E402
from app.main import app  # noqa: E402

AULA_EXEMPLO = {
    "titulo": "Caça às palavras com R",
    "objetivos": ["Ler e escrever palavras com R inicial e RR"],
    "leitura": {"texto": "Texto original: O rato Rui", "texto_original": "Rui era um rato que morava...",
                "estrategia": "Leitura com previsões", "descricao": "Mostrar o título e perguntar...",
                "minutos": 15, "perguntas": ["Onde o Rui morava?"]},
    "dinamica": {"nome": "Bingo do R", "descricao": "Cartelas com sílabas RA RE RI RO RU",
                 "minutos": 10, "materiais": ["cartelas"]},
    "desenvolvimento": [{"minutos": 15, "titulo": "Leitura", "descricao": "..."},
                        {"minutos": 45, "titulo": "Atividades", "descricao": "..."}],
    "atividade_quadro": {"enunciado": "Copie e separe as sílabas:", "itens": ["RATO", "CARRO", "RUA"]},
    "atividade_impressao": {"titulo": "Palavras com R", "instrucoes": "Capriche!", "questoes": [
        {"tipo": "caca_palavras", "enunciado": "Encontre:", "palavras": ["RATO", "CARRO", "RUA", "BARRO"]},
        {"tipo": "ligar", "enunciado": "Ligue:", "coluna_a": ["RA", "RO"], "coluna_b": ["RATO", "RODA"]},
        {"tipo": "verdadeiro_falso", "enunciado": "V ou F:", "itens": ["CARRO tem RR."]},
    ]},
    "gabarito": ["RATO, CARRO, RUA, BARRO", "RA-RATO, RO-RODA", "V"],
    "recursos": ["cartelas"],
    "avaliacao": "Observação.",
    "adaptacoes": "Para quem não lê ainda: usar figuras.",
}


def cliente_falso(capturado: dict, stop_reason="end_turn"):
    def responder(req: httpx2.Request) -> httpx2.Response:
        capturado["corpo"] = json.loads(req.content)
        capturado["beta"] = req.headers.get("anthropic-beta")
        return httpx2.Response(200, json={
            "id": "msg_teste", "type": "message", "role": "assistant", "model": ia.MODELO,
            "content": [{"type": "text", "text": json.dumps(AULA_EXEMPLO, ensure_ascii=False)}],
            "stop_reason": stop_reason, "stop_sequence": None,
            "usage": {"input_tokens": 100, "output_tokens": 500}})
    return anthropic.Anthropic(api_key="teste",
                               http_client=anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(responder)))


def test_pedido_enviado_ao_claude():
    capturado = {}
    habs = [{"codigo": "EF02LP04", "componente": "Língua Portuguesa", "origem": "BNCC",
             "descricao": "Ler e escrever corretamente palavras com sílabas CV, V, CVC, CCV."}]
    texto = ia.montar_pedido(habs, "2", "Palavras com R", ["rato"], None, 60, "turma agitada")
    aula = ia.gerar_aula(texto, cliente=cliente_falso(capturado))

    corpo = capturado["corpo"]
    assert corpo["model"] == ia.MODELO
    assert corpo["fallbacks"] == "default"
    assert "server-side-fallback-2026-07-01" in capturado["beta"]
    assert corpo["output_config"]["effort"] == ia.ESFORCO
    assert corpo["output_config"]["format"]["type"] == "json_schema"
    assert "thinking" not in corpo and "temperature" not in corpo
    pergunta = corpo["messages"][0]["content"]
    assert "EF02LP04" in pergunta and "2º ano" in pergunta and "turma agitada" in pergunta
    assert aula.atividade_impressao.questoes[0].palavras == ["RATO", "CARRO", "RUA", "BARRO"]


def test_recusa_vira_mensagem_clara():
    with pytest.raises(ia.IAIndisponivel):
        ia.gerar_aula("x", cliente=cliente_falso({}, stop_reason="refusal"))


def test_endpoint_sem_chave(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)
    monkeypatch.setattr(ia, "ARQUIVO_CHAVE", ia.ARQUIVO_CHAVE.with_name("nao_existe.txt"))
    with TestClient(app) as c:
        assert c.get("/api/ia/status").json()["disponivel"] is False
        r = c.post("/api/planos/esboco-ia", json={"habilidades": ["EF02LP04"], "data": "2026-12-01",
                                                  "turma": "2A", "ano_escolar": "2"})
        assert r.status_code == 503 and "chave_claude.txt" in r.json()["detail"]


def test_chave_no_arquivo(monkeypatch, tmp_path):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)
    arquivo = tmp_path / "chave_claude.txt"
    arquivo.write_text("  sk-ant-teste\n")
    monkeypatch.setattr(ia, "ARQUIVO_CHAVE", arquivo)
    assert ia.disponivel() and ia._chave_do_arquivo() == "sk-ant-teste"


def test_endpoint_completo(monkeypatch):
    monkeypatch.setattr(ia, "gerar_aula", lambda texto: ia.AulaIA.model_validate(AULA_EXEMPLO))
    with TestClient(app) as c:
        r = c.post("/api/planos/esboco-ia", json={
            "habilidades": ["EF02LP04"], "data": "2026-12-01", "turma": "2A", "ano_escolar": "2",
            "tema": "Palavras com R", "salvar": True})
        assert r.status_code == 200, r.text
        plano = r.json()
        assert plano["titulo"] == "Caça às palavras com R"
        assert plano["palavras_chave"] == ["BARRO", "CARRO", "RATO", "RUA"]
        assert plano["gerado_por"].startswith("Claude")
        folha = c.get(f"/api/planos/{plano['id']}/impressao", params={"gabarito": "true"}).text
        assert "Gabarito" in folha and "RA-RATO" in folha
        assert "Gabarito" not in c.get(f"/api/planos/{plano['id']}/impressao").text
