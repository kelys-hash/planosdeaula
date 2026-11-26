"""Páginas HTML prontas para imprimir (folha A4) e para projetar/copiar no quadro."""
from __future__ import annotations

import random
import string
from html import escape


def caca_palavras(palavras: list[str], tamanho: int | None = None, semente: int = 0) -> list[list[str]]:
    """Gera a grade do caça-palavras (horizontal e vertical, sem palavras ao contrário,
    para ficar adequado às séries iniciais)."""
    palavras = [p.upper().replace(" ", "") for p in palavras if p.strip()]
    if not palavras:
        return []
    n = tamanho or max(8, max(len(p) for p in palavras) + 2)
    rnd = random.Random(semente)
    grade = [["" for _ in range(n)] for _ in range(n)]
    for palavra in sorted(palavras, key=len, reverse=True):
        if len(palavra) > n:
            continue
        for _ in range(200):
            horizontal = rnd.random() < 0.6
            lin = rnd.randrange(n if horizontal else n - len(palavra) + 1)
            col = rnd.randrange(n - len(palavra) + 1 if horizontal else n)
            casas = [(lin, col + i) if horizontal else (lin + i, col) for i in range(len(palavra))]
            if all(grade[l][c] in ("", palavra[i]) for i, (l, c) in enumerate(casas)):
                for i, (l, c) in enumerate(casas):
                    grade[l][c] = palavra[i]
                break
    letras = string.ascii_uppercase
    return [[c or rnd.choice(letras) for c in linha] for linha in grade]


CSS_FOLHA = """
@page { size: A4; margin: 14mm; }
* { box-sizing: border-box; }
body { font-family: "Comic Sans MS", "Andika", Arial, sans-serif; font-size: 15pt; color: #222; margin: 0; }
.folha { max-width: 190mm; margin: auto; }
.cabecalho { border: 2px solid #333; border-radius: 10px; padding: 8px 12px; margin-bottom: 12px; }
.cabecalho div { margin: 4px 0; }
h1 { font-size: 20pt; text-align: center; margin: 6px 0 2px; }
.instrucoes { text-align: center; font-style: italic; margin-bottom: 10px; }
.questao { margin: 14px 0; page-break-inside: avoid; }
.questao .enunciado { font-weight: bold; margin-bottom: 6px; }
.linha { border-bottom: 1.5px solid #888; height: 30px; }
.caixa-desenho { border: 2px dashed #999; border-radius: 10px; height: 70mm; }
.opcao { display: inline-block; margin-right: 24px; }
.opcao::before { content: "◯ "; }
.vf div::before { content: "(   ) "; }
.ligar { display: flex; justify-content: space-between; width: 80%; }
.ligar div div { margin: 10px 0; }
.ligar .a div::after { content: "  •"; } .ligar .b div::before { content: "•  "; }
table.cp { border-collapse: collapse; margin: auto; }
table.cp td { border: 1px solid #bbb; width: 9mm; height: 9mm; text-align: center; font-weight: bold; }
.lista-palavras { text-align: center; margin-top: 6px; letter-spacing: 1px; }
.contas { display: grid; grid-template-columns: 1fr 1fr; gap: 14px 30px; font-size: 18pt; }
.rodape { margin-top: 18px; font-size: 8pt; color: #777; border-top: 1px solid #ccc; padding-top: 4px; }
@media print { .nao-imprimir { display: none; } }
.nao-imprimir { text-align: center; margin: 10px; }
.nao-imprimir button { font-size: 14pt; padding: 8px 20px; cursor: pointer; }
"""


def _questao(q: dict, num: int, semente: int) -> str:
    tipo = q.get("tipo", "linhas")
    corpo = ""
    if tipo == "linhas":
        corpo = '<div class="linha"></div>' * int(q.get("linhas", 3))
    elif tipo == "desenho":
        corpo = '<div class="caixa-desenho"></div>'
    elif tipo == "multipla_escolha":
        corpo = "".join(f'<span class="opcao">{escape(o)}</span>' for o in q.get("opcoes", []))
    elif tipo == "verdadeiro_falso":
        corpo = '<div class="vf">' + "".join(f"<div>{escape(i)}</div>" for i in q.get("itens", [])) + "</div>"
    elif tipo in ("completar", "contas"):
        classe = "contas" if tipo == "contas" else ""
        corpo = f'<div class="{classe}">' + "".join(f"<div>{escape(i)}</div>" for i in q.get("itens", [])) + "</div>"
    elif tipo == "ligar":
        b = list(q.get("coluna_b", []))
        random.Random(semente + num).shuffle(b)
        corpo = ('<div class="ligar"><div class="a">' + "".join(f"<div>{escape(x)}</div>" for x in q.get("coluna_a", []))
                 + '</div><div class="b">' + "".join(f"<div>{escape(x)}</div>" for x in b) + "</div></div>")
    elif tipo == "caca_palavras":
        grade = caca_palavras(q.get("palavras", []), semente=semente + num)
        corpo = ('<table class="cp">' + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in linha) + "</tr>"
                                                for linha in grade) + "</table>"
                 + '<div class="lista-palavras">' + " · ".join(escape(p.upper()) for p in q.get("palavras", []))
                 + "</div>")
    return (f'<div class="questao"><div class="enunciado">{num}. {escape(q.get("enunciado", ""))}</div>'
            f"{corpo}</div>")


def pagina_impressao(plano: dict, escola: str = "", gabarito: bool = False) -> str:
    ativ = plano.get("atividade_impressao") or {}
    semente = int(plano.get("id") or 0)
    questoes = "".join(_questao(q, i, semente) for i, q in enumerate(ativ.get("questoes", []), 1))
    codigos = ", ".join(plano.get("habilidades", []))
    respostas = ""
    if gabarito and plano.get("gabarito"):
        respostas = ('<div class="questao" style="page-break-before:always"><h1>Gabarito (professora)</h1><ol>'
                     + "".join(f"<li>{escape(r)}</li>" for r in plano["gabarito"]) + "</ol></div>")
    return f"""<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8">
<title>{escape(ativ.get('titulo', 'Atividade'))}</title><style>{CSS_FOLHA}</style></head><body>
<div class="nao-imprimir"><button onclick="window.print()">🖨️ Imprimir</button></div>
<div class="folha">
<div class="cabecalho">
  <div><b>Escola:</b> {escape(escola) or '_______________________________________________'}</div>
  <div><b>Nome:</b> ______________________________________________</div>
  <div><b>Turma:</b> {escape(plano.get('turma', ''))} &nbsp;&nbsp; <b>Data:</b> ____/____/______</div>
</div>
<h1>{escape(ativ.get('titulo', ''))}</h1>
<div class="instrucoes">{escape(ativ.get('instrucoes', ''))}</div>
{questoes}
{respostas}
<div class="rodape">Habilidades: {escape(codigos)}</div>
</div></body></html>"""


def pagina_quadro(plano: dict, caixa_alta: bool | None = None) -> str:
    q = plano.get("atividade_quadro") or {}
    if caixa_alta is None:
        caixa_alta = bool(q.get("caixa_alta"))
    transf = "uppercase" if caixa_alta else "none"
    itens = "".join(f"<p>{escape(i)}</p>" for i in q.get("itens", []))
    data = plano.get("data", "")
    if len(data) == 10:
        data = f"{data[8:10]}/{data[5:7]}/{data[0:4]}"
    return f"""<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8"><title>Quadro</title>
<style>
body {{ background: #1f3b2d; color: #f4f4ec; font-family: "Comic Sans MS", Arial, sans-serif; margin: 0;
       padding: 4vh 5vw; font-size: 4.2vh; text-transform: {transf}; line-height: 1.5; }}
.data {{ text-align: right; opacity: .85; }}
h1 {{ text-align: center; font-size: 6vh; margin: 2vh 0; text-decoration: underline; }}
.enunciado {{ font-weight: bold; }}
</style></head><body>
<div class="data">{escape(data)}</div>
<h1>{escape(plano.get('titulo', ''))}</h1>
<p class="enunciado">{escape(q.get('enunciado', ''))}</p>
{itens}
</body></html>"""
