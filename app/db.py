"""Banco de dados SQLite (um único arquivo, fácil de copiar e fazer backup)."""
from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

CAMINHO_PADRAO = Path(__file__).resolve().parent.parent / "dados" / "planos.db"

ESQUEMA = """
CREATE TABLE IF NOT EXISTS habilidade (
    codigo              TEXT PRIMARY KEY,
    codigo_bncc         TEXT NOT NULL,          -- parte BNCC do código (sem o complemento RS/CX)
    origem              TEXT NOT NULL,          -- BNCC, RS ou Caxias do Sul
    etapa               TEXT NOT NULL,          -- EI ou EF
    ano_inicio          INTEGER NOT NULL,       -- 0 na Educação Infantil
    ano_fim             INTEGER NOT NULL,
    faixa_ei            TEXT,                   -- 01, 02, 03 (só EI)
    componente_sigla    TEXT NOT NULL,
    componente          TEXT NOT NULL,
    descricao           TEXT NOT NULL,
    unidade_tematica    TEXT,
    objeto_conhecimento TEXT,
    pratica_linguagem   TEXT,
    campo_atuacao       TEXT
);
CREATE INDEX IF NOT EXISTS idx_hab_bncc ON habilidade(codigo_bncc);
CREATE INDEX IF NOT EXISTS idx_hab_comp ON habilidade(componente_sigla, ano_inicio, ano_fim);

CREATE TABLE IF NOT EXISTS plano (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    data        TEXT NOT NULL,                  -- AAAA-MM-DD
    turma       TEXT NOT NULL,
    ano_escolar TEXT NOT NULL,                  -- "EI03", "1" ... "5"
    componente  TEXT NOT NULL,
    titulo      TEXT NOT NULL,
    conteudo    TEXT NOT NULL,                  -- JSON com o restante do plano
    criado_em   TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    alterado_em TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);
CREATE INDEX IF NOT EXISTS idx_plano_data ON plano(data);

CREATE TABLE IF NOT EXISTS plano_habilidade (
    plano_id INTEGER NOT NULL REFERENCES plano(id) ON DELETE CASCADE,
    codigo   TEXT NOT NULL,
    PRIMARY KEY (plano_id, codigo)
);
CREATE INDEX IF NOT EXISTS idx_ph_codigo ON plano_habilidade(codigo);
"""


def caminho_banco() -> str:
    return os.environ.get("PLANOS_DB", str(CAMINHO_PADRAO))


@contextmanager
def conectar():
    caminho = caminho_banco()
    if caminho != ":memory:":
        Path(caminho).parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(caminho)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    try:
        yield con
        con.commit()
    finally:
        con.close()


def iniciar() -> None:
    with conectar() as con:
        con.executescript(ESQUEMA)


# ---------- habilidades ----------

def salvar_habilidades(habilidades: list[dict], sobrescrever: bool = True) -> int:
    """Grava habilidades. Com sobrescrever=False, códigos já existentes são mantidos."""
    conflito = """DO UPDATE SET
                   descricao = excluded.descricao,
                   unidade_tematica = COALESCE(excluded.unidade_tematica, habilidade.unidade_tematica),
                   objeto_conhecimento = COALESCE(excluded.objeto_conhecimento, habilidade.objeto_conhecimento),
                   pratica_linguagem = COALESCE(excluded.pratica_linguagem, habilidade.pratica_linguagem),
                   campo_atuacao = COALESCE(excluded.campo_atuacao, habilidade.campo_atuacao)""" \
        if sobrescrever else "DO NOTHING"
    with conectar() as con:
        antes = con.total_changes
        con.executemany(
            """INSERT INTO habilidade (codigo, codigo_bncc, origem, etapa, ano_inicio, ano_fim, faixa_ei, componente_sigla,
                   componente, descricao, unidade_tematica, objeto_conhecimento, pratica_linguagem, campo_atuacao)
               VALUES (:codigo, :codigo_bncc, :origem, :etapa, :ano_inicio, :ano_fim, :faixa_ei, :componente_sigla,
                   :componente, :descricao, :unidade_tematica, :objeto_conhecimento, :pratica_linguagem, :campo_atuacao)
               ON CONFLICT(codigo) """ + conflito,
            habilidades,
        )
        return con.total_changes - antes


def filtro_ano_sql(ano_escolar: str | None) -> tuple[str, list]:
    """Converte "EI03" ou "3" em condição SQL sobre a tabela habilidade."""
    if not ano_escolar:
        return "", []
    ano_escolar = ano_escolar.strip().upper()
    if ano_escolar.startswith("EI"):
        faixa = ano_escolar[2:].zfill(2) if len(ano_escolar) > 2 else None
        if faixa:
            return " AND etapa = 'EI' AND faixa_ei = ?", [faixa]
        return " AND etapa = 'EI'", []
    ano = int(ano_escolar.rstrip("º°ª").strip())
    return " AND etapa = 'EF' AND ano_inicio <= ? AND ano_fim >= ?", [ano, ano]


def buscar_habilidades(ano: str | None = None, componente: str | None = None, q: str | None = None,
                       origem: str | None = None, limite: int = 200) -> list[dict]:
    sql = "SELECT * FROM habilidade WHERE 1=1"
    params: list = []
    if origem:
        sql += " AND origem LIKE ?"; params.append(f"%{origem}%")
    cond, p = filtro_ano_sql(ano)
    sql += cond
    params += p
    if componente:
        sql += " AND (componente_sigla = ? OR componente LIKE ?)"
        params += [componente.upper(), f"%{componente}%"]
    if q:
        for palavra in q.split():
            sql += " AND (descricao LIKE ? OR codigo LIKE ? OR objeto_conhecimento LIKE ? OR unidade_tematica LIKE ?)"
            params += [f"%{palavra}%"] * 4
    sql += " ORDER BY codigo_bncc, CASE origem WHEN 'BNCC' THEN 0 WHEN 'RS' THEN 1 ELSE 2 END, codigo LIMIT ?"
    params.append(limite)
    with conectar() as con:
        return [dict(r) for r in con.execute(sql, params)]


def obter_habilidades(codigos: list[str]) -> list[dict]:
    if not codigos:
        return []
    marcas = ",".join("?" * len(codigos))
    with conectar() as con:
        linhas = {r["codigo"]: dict(r) for r in con.execute(
            f"SELECT * FROM habilidade WHERE codigo IN ({marcas})", [c.upper() for c in codigos])}
    return [linhas[c.upper()] for c in codigos if c.upper() in linhas]


def contar_habilidades() -> list[dict]:
    with conectar() as con:
        linhas = con.execute(
            "SELECT origem, etapa, componente, COUNT(*) n FROM habilidade GROUP BY 1,2,3 ORDER BY 2,3,1")
        return [dict(r) for r in linhas]


# ---------- planos ----------

_COLUNAS = ("data", "turma", "ano_escolar", "componente", "titulo")


def _linha_para_plano(con, linha) -> dict:
    plano = dict(linha)
    plano.update(json.loads(plano.pop("conteudo")))
    plano["habilidades"] = [r["codigo"] for r in con.execute(
        "SELECT codigo FROM plano_habilidade WHERE plano_id = ? ORDER BY codigo", (plano["id"],))]
    return plano


def _separar(plano: dict) -> tuple[dict, dict, list[str]]:
    plano = dict(plano)
    habilidades = [c.upper() for c in plano.pop("habilidades", [])]
    for chave in ("id", "criado_em", "alterado_em"):
        plano.pop(chave, None)
    colunas = {c: plano.pop(c) for c in _COLUNAS}
    return colunas, plano, habilidades


def criar_plano(plano: dict) -> int:
    colunas, resto, habilidades = _separar(plano)
    with conectar() as con:
        cur = con.execute(
            "INSERT INTO plano (data, turma, ano_escolar, componente, titulo, conteudo) VALUES (?,?,?,?,?,?)",
            (*[colunas[c] for c in _COLUNAS], json.dumps(resto, ensure_ascii=False)))
        pid = cur.lastrowid
        con.executemany("INSERT OR IGNORE INTO plano_habilidade VALUES (?, ?)", [(pid, c) for c in habilidades])
    return pid


def atualizar_plano(pid: int, plano: dict) -> bool:
    colunas, resto, habilidades = _separar(plano)
    with conectar() as con:
        cur = con.execute(
            """UPDATE plano SET data=?, turma=?, ano_escolar=?, componente=?, titulo=?, conteudo=?,
               alterado_em=datetime('now','localtime') WHERE id=?""",
            (*[colunas[c] for c in _COLUNAS], json.dumps(resto, ensure_ascii=False), pid))
        if not cur.rowcount:
            return False
        con.execute("DELETE FROM plano_habilidade WHERE plano_id = ?", (pid,))
        con.executemany("INSERT OR IGNORE INTO plano_habilidade VALUES (?, ?)", [(pid, c) for c in habilidades])
    return True


def obter_plano(pid: int) -> dict | None:
    with conectar() as con:
        linha = con.execute("SELECT * FROM plano WHERE id = ?", (pid,)).fetchone()
        return _linha_para_plano(con, linha) if linha else None


def excluir_plano(pid: int) -> bool:
    with conectar() as con:
        return bool(con.execute("DELETE FROM plano WHERE id = ?", (pid,)).rowcount)


def listar_planos(de: str | None = None, ate: str | None = None, turma: str | None = None,
                  componente: str | None = None, habilidade: str | None = None) -> list[dict]:
    sql = "SELECT * FROM plano WHERE 1=1"
    params: list = []
    if de:
        sql += " AND data >= ?"; params.append(de)
    if ate:
        sql += " AND data <= ?"; params.append(ate)
    if turma:
        sql += " AND turma = ?"; params.append(turma)
    if componente:
        sql += " AND componente LIKE ?"; params.append(f"%{componente}%")
    if habilidade:
        sql += " AND id IN (SELECT plano_id FROM plano_habilidade WHERE codigo = ?)"; params.append(habilidade.upper())
    sql += " ORDER BY data, id"
    with conectar() as con:
        return [_linha_para_plano(con, r) for r in con.execute(sql, params).fetchall()]


def codigos_trabalhados(turma: str | None = None, de: str | None = None, ate: str | None = None) -> dict[str, int]:
    sql = """SELECT ph.codigo, COUNT(*) n FROM plano_habilidade ph JOIN plano p ON p.id = ph.plano_id WHERE 1=1"""
    params: list = []
    if turma:
        sql += " AND p.turma = ?"; params.append(turma)
    if de:
        sql += " AND p.data >= ?"; params.append(de)
    if ate:
        sql += " AND p.data <= ?"; params.append(ate)
    sql += " GROUP BY ph.codigo"
    with conectar() as con:
        return {r["codigo"]: r["n"] for r in con.execute(sql, params)}
