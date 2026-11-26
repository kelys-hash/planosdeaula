"""Leitura e importação das habilidades da BNCC.

Entende os códigos alfanuméricos da BNCC:

  Ensino Fundamental:  EF 01 LP 01
                       │  │  │  └─ número da habilidade
                       │  │  └──── componente (LP, MA, CI, HI, GE, AR, EF, ER)
                       │  └─────── ano (01..09) ou bloco de anos (12, 15, 35 ...)
                       └────────── etapa

  Educação Infantil:   EI 03 EF 01
                       │  │  │  └─ número do objetivo
                       │  │  └──── campo de experiência (EO, CG, TS, EF, ET)
                       │  └─────── faixa etária (01 bebês, 02 bem pequenas, 03 pequenas)
                       └────────── etapa
"""
from __future__ import annotations

import csv
import io
import json
import re

COMPONENTES_EF = {
    "LP": "Língua Portuguesa",
    "MA": "Matemática",
    "CI": "Ciências",
    "HI": "História",
    "GE": "Geografia",
    "AR": "Arte",
    "EF": "Educação Física",
    "ER": "Ensino Religioso",
    "LI": "Língua Inglesa",
}

CAMPOS_EI = {
    "EO": "O eu, o outro e o nós",
    "CG": "Corpo, gestos e movimentos",
    "TS": "Traços, sons, cores e formas",
    "EF": "Escuta, fala, pensamento e imaginação",
    "ET": "Espaços, tempos, quantidades, relações e transformações",
}

FAIXAS_EI = {
    "01": "Bebês (0 a 1 ano e 6 meses)",
    "02": "Crianças bem pequenas (1 ano e 7 meses a 3 anos e 11 meses)",
    "03": "Crianças pequenas (4 anos a 5 anos e 11 meses)",
}

# Parte BNCC do código + complemento regional opcional:
#   EF01CI01          BNCC
#   EF01CI01RS-1      Referencial Curricular Gaúcho (RS)
#   EF01CI02RS-1,2,3  várias habilidades RS agrupadas
#   EF01CI02CX01      Documento Orientador de Caxias do Sul
#   EF01CI06RS-1CX04  habilidade RS adaptada por Caxias do Sul
SUFIXO = r"(?:RS\d*-?\d+(?:[,/]\d+)*-?|RS)?(?:CX\d*)?"
CODIGO_RE = re.compile(r"(E[IF])(\d{2})([A-Z]{2})(\d{2,3})(" + SUFIXO + r")")


class CodigoInvalido(ValueError):
    pass


def interpretar_codigo(codigo: str) -> dict:
    """Decompõe um código da BNCC em etapa, anos e componente."""
    codigo = re.sub(r"\s+", "", codigo).upper().strip("()").rstrip("-,/")
    m = CODIGO_RE.fullmatch(codigo)
    if not m:
        raise CodigoInvalido(f"Código BNCC inválido: {codigo!r}")
    etapa, anos, sigla, numero, sufixo = m.groups()
    regional = {
        "codigo_bncc": f"{etapa}{anos}{sigla}{numero}",
        "origem": "Caxias do Sul" if "CX" in sufixo else ("RS" if "RS" in sufixo else "BNCC"),
    }

    if etapa == "EI":
        if sigla not in CAMPOS_EI or anos not in FAIXAS_EI:
            raise CodigoInvalido(f"Código da Educação Infantil inválido: {codigo!r}")
        return {
            "codigo": codigo,
            "etapa": "EI",
            "ano_inicio": 0,
            "ano_fim": 0,
            "faixa_ei": anos,
            "componente_sigla": sigla,
            "componente": CAMPOS_EI[sigla],
            **regional,
        }

    if sigla not in COMPONENTES_EF:
        raise CodigoInvalido(f"Componente desconhecido em {codigo!r}")
    a, b = int(anos[0]), int(anos[1])
    if a == 0:  # EF01..EF09 → um único ano
        inicio = fim = b
    elif a < b:  # EF12, EF15, EF35 ... → bloco de anos
        inicio, fim = a, b
    else:
        raise CodigoInvalido(f"Ano inválido em {codigo!r}")
    return {
        "codigo": codigo,
        "etapa": "EF",
        "ano_inicio": inicio,
        "ano_fim": fim,
        "faixa_ei": None,
        "componente_sigla": sigla,
        "componente": COMPONENTES_EF[sigla],
        **regional,
    }


_CAMPOS_EXTRAS = ("unidade_tematica", "objeto_conhecimento", "pratica_linguagem", "campo_atuacao")


def _normalizar_registro(reg: dict) -> dict:
    reg = {str(k).strip().lower(): (v.strip() if isinstance(v, str) else v) for k, v in reg.items()}
    codigo = reg.get("codigo") or reg.get("código") or reg.get("code")
    descricao = reg.get("descricao") or reg.get("descrição") or reg.get("habilidade") or reg.get("texto")
    if not codigo or not descricao:
        raise CodigoInvalido("Cada registro precisa de 'codigo' e 'descricao'.")
    info = interpretar_codigo(codigo)
    info["descricao"] = descricao
    for campo in _CAMPOS_EXTRAS:
        info[campo] = reg.get(campo) or None
    return info


def ler_csv(conteudo: str) -> list[dict]:
    amostra = conteudo[:2048]
    delimitador = ";" if amostra.count(";") > amostra.count(",") else ","
    leitor = csv.DictReader(io.StringIO(conteudo), delimiter=delimitador)
    return [_normalizar_registro(linha) for linha in leitor if any((v or "").strip() for v in linha.values())]


def ler_json(conteudo: str) -> list[dict]:
    dados = json.loads(conteudo)
    if isinstance(dados, dict):
        dados = dados.get("habilidades", [])
    return [_normalizar_registro(r) for r in dados]


def ler_texto(texto: str, extras: dict | None = None) -> list[dict]:
    """Lê texto colado do PDF da BNCC.

    Cada habilidade começa com o código entre parênteses; o texto que vem
    depois (mesmo quebrado em várias linhas) é a descrição.
    """
    extras = extras or {}
    texto = texto.replace("\t", " ")
    partes = CODIGO_TEXTO_RE.split(texto)
    # split devolve: [antes, cod1, desc1, cod2, desc2, ...]
    vistos: dict[str, dict] = {}
    for i in range(1, len(partes), 2):
        codigo = partes[i]
        descricao = _limpar_descricao(partes[i + 1] if i + 1 < len(partes) else "")
        if len(descricao) < 10:
            continue
        try:
            info = interpretar_codigo(codigo)
        except CodigoInvalido:
            continue
        info["descricao"] = descricao
        for campo in _CAMPOS_EXTRAS:
            info[campo] = extras.get(campo)
        # a BNCC repete habilidades em várias tabelas: fica a primeira ocorrência
        vistos.setdefault(info["codigo"], info)
    return list(vistos.values())


# Código entre parênteses "(EF01LP01)" em qualquer lugar, ou sem parênteses no começo da linha
_COD_TXT = r"E[IF]\d{2}[A-Z]{2}\d{2,3} ?" + SUFIXO
CODIGO_TEXTO_RE = re.compile(r"(?:\(\s*|(?<=\n)\s*|^\s*)(" + _COD_TXT + r")\s*\)?")


def _limpar_descricao(trecho: str) -> str:
    """Toda habilidade da BNCC termina com ponto final. Nas tabelas do PDF,
    depois da habilidade vêm cabeçalhos e outras colunas; corta-se ali."""
    linhas = []
    for linha in trecho.splitlines():
        linha = linha.strip()
        if not linha and not linhas:
            continue
        linhas.append(linha)
        if re.search(r"[.!?]\s*$", linha) and not re.search(r"\b(etc|ex|p|Ex)\.\s*$", linha):
            break
    descricao = " ".join(" ".join(linhas).split())
    descricao = re.sub(r"(\w)- (\w)", r"\1\2", descricao)  # palavras hifenizadas na quebra de linha
    descricao = re.sub(r"\b([TVWYF]) ([a-zà-ú])", r"\1\2", descricao)  # "T erra" -> "Terra" (espaçamento do PDF)
    descricao = re.sub(r"\s+([,;:.])", r"\1", descricao)
    return descricao
