"""Testes do uso online: login, geração em segundo plano e backup."""
import os
import sqlite3
import tempfile
import time

os.environ.setdefault("PLANOS_DB", os.path.join(tempfile.mkdtemp(), "teste_online.db"))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import auth, ia  # noqa: E402
from app.main import app  # noqa: E402
from test_ia import AULA_EXEMPLO  # noqa: E402


@pytest.fixture
def com_senha(monkeypatch):
    monkeypatch.setenv("PLANOS_SENHA", "girassol123")
    monkeypatch.setenv("PLANOS_SEGREDO", "segredo-de-teste")
    auth._tentativas.clear()
    with TestClient(app) as c:
        yield c


def test_bloqueia_sem_login(com_senha):
    c = com_senha
    assert c.get("/api/planos").status_code == 401
    r = c.get("/", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/login"
    assert c.get("/api/planos/1/impressao").status_code == 401
    assert c.get("/api/backup").status_code == 401
    # rotas livres
    assert c.get("/saude").json() == {"ok": True}
    assert c.get("/manifest.webmanifest").status_code == 200
    assert c.get("/static/icone-192.png").status_code == 200
    assert "Senha" in c.get("/login").text


def test_login_e_logout(com_senha):
    c = com_senha
    r = c.post("/login", data={"senha": "errada"})
    assert r.status_code == 401 and "Senha incorreta" in r.text
    r = c.post("/login", data={"senha": "girassol123"}, follow_redirects=False)
    assert r.status_code == 303 and auth.NOME_COOKIE in r.headers["set-cookie"]
    assert "httponly" in r.headers["set-cookie"].lower()
    assert c.get("/api/planos").status_code == 200
    c.get("/logout")
    assert c.get("/api/planos").status_code == 401


def test_cookie_falsificado_ou_vencido(com_senha):
    c = com_senha
    c.cookies.set(auth.NOME_COOKIE, f"{int(time.time()) + 999}.assinaturafalsa")
    assert c.get("/api/planos").status_code == 401
    assert not auth.token_valido(f"{int(time.time()) - 10}.x")


def test_trocar_senha_desconecta(com_senha, monkeypatch):
    token = auth.criar_token()
    assert auth.token_valido(token)
    monkeypatch.setenv("PLANOS_SENHA", "nova-senha")
    assert not auth.token_valido(token)


def test_bloqueio_por_tentativas(com_senha, monkeypatch):
    monkeypatch.setattr(auth.time, "sleep", lambda s: None, raising=False)
    import app.main as principal
    monkeypatch.setattr(principal.time, "sleep", lambda s: None)
    for _ in range(auth.MAX_TENTATIVAS):
        com_senha.post("/login", data={"senha": "x"})
    r = com_senha.post("/login", data={"senha": "girassol123"})
    assert r.status_code == 429


def test_tarefa_ia_e_backup(monkeypatch):
    monkeypatch.delenv("PLANOS_SENHA", raising=False)
    monkeypatch.setattr(ia, "gerar_aula", lambda texto: ia.AulaIA.model_validate(AULA_EXEMPLO))
    with TestClient(app) as c:
        r = c.post("/api/ia/tarefas", json={"habilidades": ["EF02LP04"], "data": "2026-12-01",
                                            "turma": "2A", "ano_escolar": "2"})
        assert r.status_code == 202
        tid = r.json()["id"]
        for _ in range(50):
            t = c.get(f"/api/ia/tarefas/{tid}").json()
            if t["estado"] != "rodando":
                break
            time.sleep(0.1)
        assert t["estado"] == "pronto" and t["plano"]["titulo"] == AULA_EXEMPLO["titulo"]
        assert c.get("/api/ia/tarefas/naoexiste").status_code == 404

        r = c.get("/api/backup")
        assert r.status_code == 200 and "attachment" in r.headers["content-disposition"]
        arquivo = os.path.join(tempfile.mkdtemp(), "b.db")
        open(arquivo, "wb").write(r.content)
        con = sqlite3.connect(arquivo)
        assert con.execute("SELECT COUNT(*) FROM habilidade").fetchone()[0] > 2000
        con.close()


def test_tarefa_ia_com_erro(monkeypatch):
    monkeypatch.delenv("PLANOS_SENHA", raising=False)

    def falha(texto):
        raise ia.IAIndisponivel("chave inválida")
    monkeypatch.setattr(ia, "gerar_aula", falha)
    with TestClient(app) as c:
        tid = c.post("/api/ia/tarefas", json={"habilidades": ["EF02LP04"], "data": "2026-12-01",
                                              "turma": "2A", "ano_escolar": "2"}).json()["id"]
        for _ in range(50):
            t = c.get(f"/api/ia/tarefas/{tid}").json()
            if t["estado"] != "rodando":
                break
            time.sleep(0.1)
        assert t["estado"] == "erro" and "chave inválida" in t["erro"]
