"""Login com senha (necessário quando o sistema está na internet).

- PLANOS_SENHA: a senha de acesso. Sem ela, o sistema fica aberto (uso só no próprio computador).
- PLANOS_SEGREDO: chave usada para assinar o cookie de sessão (gerada automaticamente se faltar).
"""
from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import threading
import time
from html import escape
from pathlib import Path

NOME_COOKIE = "planos_sessao"
DURACAO_SESSAO = 30 * 24 * 3600  # 30 dias
MAX_TENTATIVAS = 5
BLOQUEIO_SEG = 15 * 60

ROTAS_LIVRES = {"/login", "/logout", "/saude", "/manifest.webmanifest", "/icone.svg"}

_tentativas: dict[str, list[float]] = {}
_trava = threading.Lock()


def senha_configurada() -> str | None:
    return os.environ.get("PLANOS_SENHA") or None


def _segredo() -> bytes:
    valor = os.environ.get("PLANOS_SEGREDO")
    if not valor:
        from .db import caminho_banco
        arquivo = Path(caminho_banco()).with_name("segredo_sessao.txt")
        if arquivo.exists():
            valor = arquivo.read_text().strip()
        else:
            valor = secrets.token_hex(32)
            arquivo.parent.mkdir(parents=True, exist_ok=True)
            arquivo.write_text(valor)
        os.environ["PLANOS_SEGREDO"] = valor
    # a assinatura muda se a senha mudar: trocar a senha desconecta todos os aparelhos
    return hashlib.sha256((valor + "|" + (senha_configurada() or "")).encode()).digest()


def criar_token() -> str:
    validade = str(int(time.time()) + DURACAO_SESSAO)
    assinatura = hmac.new(_segredo(), validade.encode(), hashlib.sha256).hexdigest()
    return f"{validade}.{assinatura}"


def token_valido(token: str | None) -> bool:
    if not token or "." not in token:
        return False
    validade, assinatura = token.split(".", 1)
    esperado = hmac.new(_segredo(), validade.encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(assinatura, esperado) and validade.isdigit() and int(validade) > time.time()


def bloqueado(ip: str) -> bool:
    with _trava:
        agora = time.time()
        recentes = [t for t in _tentativas.get(ip, []) if agora - t < BLOQUEIO_SEG]
        _tentativas[ip] = recentes
        return len(recentes) >= MAX_TENTATIVAS


def registrar_falha(ip: str) -> None:
    with _trava:
        _tentativas.setdefault(ip, []).append(time.time())


def senha_correta(tentativa: str) -> bool:
    senha = senha_configurada() or ""
    return hmac.compare_digest(tentativa.encode(), senha.encode())


def pagina_login(erro: str = "") -> str:
    aviso = f'<p class="erro">{escape(erro)}</p>' if erro else ""
    return f"""<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Entrar — Meus Planos de Aula</title>
<link rel="manifest" href="/manifest.webmanifest"><meta name="theme-color" content="#6c4ab6">
<style>
body {{ font-family: system-ui, Arial, sans-serif; background: #6c4ab6; margin: 0; min-height: 100vh;
       display: flex; align-items: center; justify-content: center; }}
form {{ box-sizing: border-box; background: #fff; padding: 28px; border-radius: 16px; width: min(90vw, 360px); box-shadow: 0 8px 30px #0003; }}
h1 {{ color: #6c4ab6; font-size: 22px; margin: 0 0 18px; text-align: center; }}
input {{ width: 100%; box-sizing: border-box; font-size: 18px; padding: 12px; border: 1px solid #ccc; border-radius: 8px; }}
button {{ width: 100%; margin-top: 14px; font-size: 18px; padding: 12px; border: 0; border-radius: 8px;
         background: #6c4ab6; color: #fff; }}
.erro {{ color: #b33; text-align: center; }}
</style></head><body>
<form method="post" action="/login">
  <h1>📚 Meus Planos de Aula</h1>
  {aviso}
  <input type="password" name="senha" placeholder="Senha" autocomplete="current-password" autofocus required>
  <button type="submit">Entrar</button>
</form></body></html>"""
