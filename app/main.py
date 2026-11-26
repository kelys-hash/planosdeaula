"""API de Planos de Aula ligados à BNCC (Educação Infantil ao 5º ano).

Rodar:  uvicorn app.main:app --reload
Docs interativas: http://localhost:8000/docs
"""
from __future__ import annotations

import json
import os
import sqlite3
import tempfile
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from fastapi import Body, FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.background import BackgroundTask
from pydantic import BaseModel, ConfigDict, Field

from . import auth, bncc, db, ia, impressao, sugestoes

PASTA = Path(__file__).resolve().parent
DADOS_INICIAIS = PASTA.parent / "dados" / "habilidades_ei_ao_5ano.json"
DIAS = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"]


def carregar_dados_iniciais() -> int:
    if not DADOS_INICIAIS.exists():
        return 0
    return db.salvar_habilidades(bncc.ler_json(DADOS_INICIAIS.read_text(encoding="utf-8")), sobrescrever=False)


@asynccontextmanager
async def ciclo_de_vida(_app: FastAPI):
    db.iniciar()
    if not db.contar_habilidades():
        carregar_dados_iniciais()
    if not auth.senha_configurada():
        print("AVISO: PLANOS_SENHA não definida — o sistema está SEM senha (use só no seu computador).")
    yield


app = FastAPI(
    title="Planos de Aula — BNCC",
    description="Organize planos de aula da Educação Infantil ao 5º ano ligados às habilidades da BNCC, "
                "do Referencial Curricular Gaúcho e do Documento Orientador de Caxias do Sul.",
    version="1.0.0",
    lifespan=ciclo_de_vida,
)


app.mount("/static", StaticFiles(directory=PASTA / "static"), name="static")

# ------------------------------------------------------------------ login
@app.middleware("http")
async def exigir_login(request: Request, chamar):
    caminho = request.url.path
    if not auth.senha_configurada() or caminho in auth.ROTAS_LIVRES or caminho.startswith("/static/"):
        return await chamar(request)
    if auth.token_valido(request.cookies.get(auth.NOME_COOKIE)):
        return await chamar(request)
    if request.url.path.startswith("/api/"):
        return JSONResponse({"detail": "Faça login novamente."}, status_code=401)
    return RedirectResponse("/login", status_code=303)


def _ip(request: Request) -> str:
    encaminhado = request.headers.get("x-forwarded-for", "")
    return encaminhado.split(",")[0].strip() or (request.client.host if request.client else "?")


@app.get("/login", include_in_schema=False)
def tela_login():
    return HTMLResponse(auth.pagina_login())


@app.post("/login", include_in_schema=False)
def fazer_login(request: Request, senha: str = Form(...)):
    ip = _ip(request)
    if auth.bloqueado(ip):
        return HTMLResponse(auth.pagina_login("Muitas tentativas. Espere 15 minutos."), status_code=429)
    if not auth.senha_correta(senha):
        auth.registrar_falha(ip)
        time.sleep(1)
        return HTMLResponse(auth.pagina_login("Senha incorreta."), status_code=401)
    resposta = RedirectResponse("/", status_code=303)
    https = request.headers.get("x-forwarded-proto", request.url.scheme) == "https"
    resposta.set_cookie(auth.NOME_COOKIE, auth.criar_token(), max_age=auth.DURACAO_SESSAO,
                        httponly=True, samesite="lax", secure=https)
    return resposta


@app.get("/logout", include_in_schema=False)
def sair():
    resposta = RedirectResponse("/login", status_code=303)
    resposta.delete_cookie(auth.NOME_COOKIE)
    return resposta


@app.get("/saude", include_in_schema=False)
def saude():
    return {"ok": True}


@app.get("/manifest.webmanifest", include_in_schema=False)
def manifesto():
    return JSONResponse({
        "name": "Meus Planos de Aula", "short_name": "Planos", "start_url": "/", "display": "standalone",
        "background_color": "#faf9fd", "theme_color": "#6c4ab6", "lang": "pt-BR",
        "icons": [{"src": "/static/icone-192.png", "sizes": "192x192", "type": "image/png"},
                  {"src": "/static/icone-512.png", "sizes": "512x512", "type": "image/png"},
                  {"src": "/icone.svg", "sizes": "any", "type": "image/svg+xml"}],
    }, media_type="application/manifest+json")


@app.get("/icone.svg", include_in_schema=False)
def icone():
    return FileResponse(PASTA / "static" / "icone.svg", media_type="image/svg+xml")


# ------------------------------------------------------------------ modelos
class Plano(BaseModel):
    """Plano de aula. Além dos campos abaixo, aceita qualquer outro campo (leitura, dinamica,
    desenvolvimento, atividade_quadro, atividade_impressao, recursos, avaliacao ...)."""
    model_config = ConfigDict(extra="allow")
    data: date
    turma: str = Field(examples=["3º ano A"])
    ano_escolar: str = Field(description='"EI01", "EI02", "EI03" ou "1" a "5"', examples=["3"])
    componente: str = Field(examples=["Língua Portuguesa"])
    titulo: str
    habilidades: list[str] = []


class PedidoEsboco(BaseModel):
    habilidades: list[str] = Field(min_length=1, examples=[["EF03LP01", "EF35LP01"]])
    data: date
    turma: str
    ano_escolar: str
    tema: str = ""
    palavras_chave: list[str] = Field(default=[], description="usadas no caça-palavras e nas atividades")
    minutos_leitura: int | None = None
    duracao_min: int = 60
    salvar: bool = False


class PedidoIA(PedidoEsboco):
    orientacoes: str = Field("", description="ex.: turma agitada; 2 alunos não alfabetizados; usar material reciclado",
                             examples=["Turma muito agitada, quero algo com movimento."])


class TextoBNCC(BaseModel):
    texto: str = Field(description='Texto colado do documento, ex.: "(EF01LP01) Reconhecer que textos ..."')
    unidade_tematica: str | None = None
    objeto_conhecimento: str | None = None
    sobrescrever: bool = True


def _validar_codigos(codigos: list[str]) -> list[str]:
    try:
        return [bncc.interpretar_codigo(c)["codigo"] for c in codigos]
    except bncc.CodigoInvalido as e:
        raise HTTPException(422, str(e))


def _plano_dict(plano: Plano) -> dict:
    d = plano.model_dump(mode="json")
    d["habilidades"] = _validar_codigos(d.get("habilidades", []))
    return d


def _plano_ou_404(pid: int) -> dict:
    plano = db.obter_plano(pid)
    if not plano:
        raise HTTPException(404, "Plano não encontrado")
    return plano


# ------------------------------------------------------------------ interface
@app.get("/", include_in_schema=False)
def inicio():
    return FileResponse(PASTA / "static" / "index.html")


# ------------------------------------------------------------------ habilidades
@app.get("/api/habilidades", tags=["BNCC"])
def listar_habilidades(
    ano: str | None = Query(None, description='"EI03" ou "1" a "5"'),
    componente: str | None = Query(None, description="sigla (LP, MA, CI, HI, GE, EO, CG ...) ou nome"),
    q: str | None = Query(None, description="palavras para buscar na descrição"),
    origem: str | None = Query(None, description="BNCC, RS ou Caxias"),
    limite: int = 200,
):
    return db.buscar_habilidades(ano, componente, q, origem, limite)


@app.get("/api/habilidades/resumo", tags=["BNCC"])
def resumo_habilidades():
    return db.contar_habilidades()


@app.get("/api/habilidades/{codigo}", tags=["BNCC"])
def obter_habilidade(codigo: str):
    achadas = db.obter_habilidades([codigo])
    if not achadas:
        raise HTTPException(404, "Habilidade não cadastrada")
    hab = achadas[0]
    with db.conectar() as con:
        hab["relacionadas"] = [dict(r) for r in con.execute(
            "SELECT codigo, origem, descricao FROM habilidade WHERE codigo_bncc = ? AND codigo <> ? ORDER BY codigo",
            (hab["codigo_bncc"], hab["codigo"]))]
    hab["planos"] = [{"id": p["id"], "data": p["data"], "titulo": p["titulo"], "turma": p["turma"]}
                     for p in db.listar_planos(habilidade=hab["codigo"])]
    return hab


@app.post("/api/bncc/importar-arquivo", tags=["BNCC"])
async def importar_arquivo(arquivo: UploadFile = File(...), sobrescrever: bool = True):
    """Importa um arquivo .csv, .json ou .txt (texto copiado do documento)."""
    conteudo = (await arquivo.read()).decode("utf-8-sig")
    nome = (arquivo.filename or "").lower()
    try:
        if nome.endswith(".json"):
            habs = bncc.ler_json(conteudo)
        elif nome.endswith(".csv"):
            habs = bncc.ler_csv(conteudo)
        else:
            habs = bncc.ler_texto(conteudo)
    except (bncc.CodigoInvalido, json.JSONDecodeError) as e:
        raise HTTPException(422, str(e))
    return {"lidas": len(habs), "gravadas": db.salvar_habilidades(habs, sobrescrever)}


@app.post("/api/bncc/importar-texto", tags=["BNCC"])
def importar_texto(pedido: TextoBNCC):
    """Cole o texto do documento (com os códigos entre parênteses ou no começo da linha)."""
    habs = bncc.ler_texto(pedido.texto, pedido.model_dump())
    if not habs:
        raise HTTPException(422, "Nenhuma habilidade encontrada. Os códigos precisam aparecer como (EF01LP01).")
    return {"lidas": len(habs), "gravadas": db.salvar_habilidades(habs, pedido.sobrescrever),
            "codigos": [h["codigo"] for h in habs]}


@app.post("/api/bncc/recarregar-dados-iniciais", tags=["BNCC"])
def recarregar():
    """Carrega de novo o arquivo dados/habilidades_ei_ao_5ano.json (não apaga o que você editou)."""
    return {"gravadas": carregar_dados_iniciais()}


# ------------------------------------------------------------------ planos
@app.get("/api/planos", tags=["Planos"])
def listar_planos(de: date | None = None, ate: date | None = None, turma: str | None = None,
                  componente: str | None = None, habilidade: str | None = None):
    return db.listar_planos(de and de.isoformat(), ate and ate.isoformat(), turma, componente, habilidade)


@app.post("/api/planos", status_code=201, tags=["Planos"])
def criar_plano(plano: Plano):
    pid = db.criar_plano(_plano_dict(plano))
    return db.obter_plano(pid)


@app.get("/api/planos/{pid}", tags=["Planos"])
def obter_plano(pid: int):
    plano = _plano_ou_404(pid)
    plano["habilidades_detalhe"] = db.obter_habilidades(plano["habilidades"])
    return plano


@app.put("/api/planos/{pid}", tags=["Planos"])
def atualizar_plano(pid: int, plano: Plano):
    if not db.atualizar_plano(pid, _plano_dict(plano)):
        raise HTTPException(404, "Plano não encontrado")
    return db.obter_plano(pid)


@app.delete("/api/planos/{pid}", status_code=204, tags=["Planos"])
def excluir_plano(pid: int):
    if not db.excluir_plano(pid):
        raise HTTPException(404, "Plano não encontrado")


@app.post("/api/planos/{pid}/duplicar", status_code=201, tags=["Planos"])
def duplicar_plano(pid: int, data: date = Body(..., embed=True), turma: str | None = Body(None, embed=True)):
    """Copia um plano para outro dia (ou outra turma)."""
    plano = _plano_ou_404(pid)
    plano["data"] = data.isoformat()
    if turma:
        plano["turma"] = turma
    return db.obter_plano(db.criar_plano(plano))


@app.post("/api/planos/esboco", tags=["Planos"])
def esboco(pedido: PedidoEsboco):
    """Monta um plano inicial (leitura + dinâmica + quadro + folha) a partir das habilidades."""
    codigos = _validar_codigos(pedido.habilidades)
    habs = db.obter_habilidades(codigos)
    faltando = sorted(set(codigos) - {h["codigo"] for h in habs})
    if faltando:
        raise HTTPException(404, f"Habilidades não cadastradas: {', '.join(faltando)}")
    plano = sugestoes.gerar_esboco(habs, pedido.data.isoformat(), pedido.turma, pedido.ano_escolar,
                                   pedido.tema, pedido.palavras_chave, pedido.minutos_leitura, pedido.duracao_min)
    if pedido.salvar:
        return db.obter_plano(db.criar_plano(plano))
    return plano


@app.get("/api/ia/status", tags=["Claude"])
def ia_status():
    """Diz se a integração com o Claude está configurada."""
    return {"disponivel": ia.disponivel(), "modelo": ia.MODELO}


@app.post("/api/planos/esboco-ia", tags=["Claude"])
def esboco_ia(pedido: PedidoIA):
    """Gera a aula completa com o Claude: leitura, dinâmica, quadro, folha com questões reais e gabarito.
    Leva de 30 segundos a 2 minutos."""
    codigos = _validar_codigos(pedido.habilidades)
    habs = db.obter_habilidades(codigos)
    faltando = sorted(set(codigos) - {h["codigo"] for h in habs})
    if faltando:
        raise HTTPException(404, f"Habilidades não cadastradas: {', '.join(faltando)}")
    texto = ia.montar_pedido(habs, pedido.ano_escolar, pedido.tema, pedido.palavras_chave,
                             pedido.minutos_leitura, pedido.duracao_min, pedido.orientacoes)
    try:
        aula = ia.gerar_aula(texto)
    except ia.IAIndisponivel as e:
        raise HTTPException(503, str(e))
    plano = ia.aula_para_plano(aula, habs, pedido.data.isoformat(), pedido.turma, pedido.ano_escolar,
                               pedido.tema, pedido.duracao_min)
    if pedido.salvar:
        return db.obter_plano(db.criar_plano(plano))
    return plano


_executor = ThreadPoolExecutor(max_workers=2)
_tarefas: dict[str, dict] = {}
_trava_tarefas = threading.Lock()


def _rodar_tarefa(tid: str, pedido: PedidoIA) -> None:
    try:
        resultado = esboco_ia(pedido)
        estado = {"estado": "pronto", "plano": resultado}
    except HTTPException as e:
        estado = {"estado": "erro", "erro": e.detail}
    except Exception as e:  # noqa: BLE001
        estado = {"estado": "erro", "erro": f"Erro inesperado: {e}"}
    with _trava_tarefas:
        _tarefas[tid].update(estado, terminou=time.time())


@app.post("/api/ia/tarefas", status_code=202, tags=["Claude"])
def iniciar_tarefa_ia(pedido: PedidoIA):
    """Igual a /api/planos/esboco-ia, mas responde na hora com um número de tarefa.
    Consulte /api/ia/tarefas/{id} a cada poucos segundos (bom para celular e para hospedagens
    que cortam pedidos demorados)."""
    _validar_codigos(pedido.habilidades)
    agora = time.time()
    with _trava_tarefas:
        for antigo in [k for k, v in _tarefas.items() if agora - v["inicio"] > 3600]:
            del _tarefas[antigo]
        tid = uuid.uuid4().hex
        _tarefas[tid] = {"estado": "rodando", "inicio": agora}
    _executor.submit(_rodar_tarefa, tid, pedido)
    return {"id": tid, "estado": "rodando"}


@app.get("/api/ia/tarefas/{tid}", tags=["Claude"])
def consultar_tarefa_ia(tid: str):
    with _trava_tarefas:
        tarefa = _tarefas.get(tid)
        if not tarefa:
            raise HTTPException(404, "Tarefa não encontrada (o servidor pode ter reiniciado). Gere de novo.")
        return {"id": tid, "segundos": round(time.time() - tarefa["inicio"]), **{
            k: v for k, v in tarefa.items() if k in ("estado", "plano", "erro")}}


# ------------------------------------------------------------------ backup
@app.get("/api/backup", tags=["Organização"])
def baixar_backup():
    """Baixa uma cópia completa do banco de dados (planos + habilidades). Guarde no seu computador."""
    fd, destino = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    with db.conectar() as origem:
        copia = sqlite3.connect(destino)
        origem.backup(copia)
        copia.close()
    nome = f"planos-backup-{date.today().isoformat()}.db"
    return FileResponse(destino, filename=nome, media_type="application/octet-stream",
                        background=BackgroundTask(os.remove, destino))


@app.get("/api/planos/{pid}/impressao", response_class=HTMLResponse, tags=["Impressão"])
def imprimir(pid: int, escola: str = "", gabarito: bool = False):
    """Folha A4 da atividade impressa (abra no navegador e imprima). gabarito=true mostra as respostas."""
    return impressao.pagina_impressao(_plano_ou_404(pid), escola, gabarito)


@app.get("/api/planos/{pid}/quadro", response_class=HTMLResponse, tags=["Impressão"])
def quadro(pid: int, caixa_alta: bool | None = None):
    """Atividade do quadro em letras grandes (para projetar ou ter como modelo)."""
    return impressao.pagina_quadro(_plano_ou_404(pid), caixa_alta)


# ------------------------------------------------------------------ organização
@app.get("/api/semana", tags=["Organização"])
def semana(dia: date = Query(default_factory=date.today, description="qualquer dia da semana desejada"),
           turma: str | None = None):
    """Planos da semana (segunda a sexta), com aviso dos dias sem momento de leitura."""
    segunda = dia - timedelta(days=dia.weekday())
    dias = []
    for i in range(5):
        d = segunda + timedelta(days=i)
        planos = db.listar_planos(d.isoformat(), d.isoformat(), turma)
        dias.append({
            "data": d.isoformat(),
            "dia": DIAS[i],
            "planos": [{"id": p["id"], "titulo": p["titulo"], "componente": p["componente"], "turma": p["turma"],
                        "habilidades": p["habilidades"], "leitura": p.get("leitura")} for p in planos],
            "tem_leitura": any((p.get("leitura") or {}).get("minutos") for p in planos),
        })
    return {"inicio": segunda.isoformat(), "fim": (segunda + timedelta(days=4)).isoformat(), "dias": dias}


@app.get("/api/relatorios/cobertura", tags=["Organização"])
def cobertura(ano: str = Query(..., description='"EI03" ou "1" a "5"'), componente: str | None = None,
              turma: str | None = None, de: date | None = None, ate: date | None = None,
              origem: str | None = Query(None, description="BNCC, RS ou Caxias")):
    """Quais habilidades do ano já foram trabalhadas e quais ainda faltam."""
    habs = db.buscar_habilidades(ano, componente, origem=origem, limite=100000)
    usadas = db.codigos_trabalhados(turma, de and de.isoformat(), ate and ate.isoformat())
    trabalhadas = [{**h, "vezes": usadas[h["codigo"]]} for h in habs if h["codigo"] in usadas]
    faltam = [h for h in habs if h["codigo"] not in usadas]
    total = len(habs) or 1
    return {"total": len(habs), "trabalhadas": len(trabalhadas), "percentual": round(100 * len(trabalhadas) / total, 1),
            "lista_trabalhadas": trabalhadas, "lista_faltam": faltam}


@app.get("/api/leitura-diaria", tags=["Organização"])
def leitura_diaria(de: date, ate: date, turma: str | None = None):
    """Histórico do momento de leitura: o que foi lido em cada dia."""
    registros = []
    for p in db.listar_planos(de.isoformat(), ate.isoformat(), turma):
        leitura = p.get("leitura") or {}
        if leitura.get("minutos"):
            registros.append({"data": p["data"], "turma": p["turma"], "plano_id": p["id"], **leitura})
    return registros


# ------------------------------------------------------------------ sugestões
@app.get("/api/sugestoes/dinamicas", tags=["Sugestões"])
def dinamicas(componente: str | None = Query(None, description="LP, MA, CI, HI, GE ou EI")) -> Any:
    if componente:
        return sugestoes.DINAMICAS.get(componente.upper(), [])
    return sugestoes.DINAMICAS


@app.get("/api/sugestoes/leitura", tags=["Sugestões"])
def estrategias_leitura():
    return {"estrategias": sugestoes.ESTRATEGIAS_LEITURA, "perguntas": sugestoes.PERGUNTAS_LEITURA}
