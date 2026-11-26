"""Extrai habilidades dos PDFs curriculares (BNCC, Referencial Gaúcho, Caxias do Sul) para JSON.

Uso:
    python -m ferramentas.extrair_pdf saida.json arquivo1.pdf [arquivo2.pdf ...] [--ate-ano 5]

Também aceita arquivos .txt (texto já extraído). Precisa de `pypdf` para ler PDF.
Os arquivos são lidos na ordem dada: se um código aparecer em mais de um, vale o primeiro.
"""
from __future__ import annotations

import argparse
import json
import logging
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.bncc import ler_texto  # noqa: E402

PALAVRA_RE = re.compile(r"[A-Za-zÀ-ÿ]+")


def texto_do_arquivo(caminho: Path) -> str:
    if caminho.suffix.lower() == ".txt":
        return caminho.read_text(encoding="utf-8")
    import pypdf
    logging.disable(logging.CRITICAL)
    leitor = pypdf.PdfReader(str(caminho), strict=False)
    return "\n".join((p.extract_text() or "") for p in leitor.pages)


def corrigir_ligaduras(texto: str, vocabulario: set[str]) -> str:
    """Alguns PDFs perdem a ligadura "fi"/"fl" ("Identifcar", "grafcamente").
    Para cada palavra desconhecida, tenta reinserir o "i"/"l" depois do "f" e
    aceita a correção somente se a palavra resultante existe no vocabulário."""
    cache: dict[str, str] = {}

    def consertar(m: re.Match) -> str:
        palavra = m.group(0)
        if "f" not in palavra or palavra.lower() in vocabulario:
            return palavra
        if palavra in cache:
            return cache[palavra]
        resultado = palavra
        for i, letra in enumerate(palavra):
            if letra in "fF":
                for extra in ("i", "l"):
                    candidata = palavra[: i + 1] + extra + palavra[i + 1:]
                    if candidata.lower() in vocabulario:
                        resultado = candidata
                        break
                if resultado != palavra:
                    break
        cache[palavra] = resultado
        return resultado

    return PALAVRA_RE.sub(consertar, texto)


def limpar_texto(texto: str) -> str:
    # linhas só com número = número de página no meio da tabela
    texto = re.sub(r"(?m)^\s*\d{1,4}\s*$", "", texto)
    texto = re.sub(r"(?<=[a-zà-ú,]) \d{1,4} (?=[a-zà-ú])", " ", texto)
    # "EF04GE06RS - 01" -> "EF04GE06RS-01"
    texto = re.sub(r"(E[IF]\d{2}[A-Z]{2}\d{2,3}) ?RS ?- ?(\d)", r"\1RS-\2", texto)
    return texto


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("saida")
    ap.add_argument("arquivos", nargs="+")
    ap.add_argument("--ate-ano", type=int, default=5, help="guarda só até este ano (0 = só Ed. Infantil)")
    args = ap.parse_args()

    textos = [(Path(a), texto_do_arquivo(Path(a))) for a in args.arquivos]
    contagens = [Counter(p.lower() for p in PALAVRA_RE.findall(t)) for _, t in textos]

    habilidades: dict[str, dict] = {}
    for i, (caminho, texto) in enumerate(textos):
        # vocabulário de referência = palavras dos OUTROS documentos
        # (no documento com defeito, a forma errada também é frequente)
        outros = Counter()
        for j, c in enumerate(contagens):
            if j != i:
                outros.update(c)
        texto = limpar_texto(corrigir_ligaduras(texto, {p for p, n in outros.items() if n >= 2}))
        novas = 0
        for h in ler_texto(texto):
            if h["ano_inicio"] > args.ate_ano:
                continue
            if h["codigo"] not in habilidades:
                habilidades[h["codigo"]] = h
                novas += 1
        print(f"{caminho.name}: {novas} habilidades novas", file=sys.stderr)

    lista = sorted(habilidades.values(), key=lambda h: h["codigo"])
    Path(args.saida).write_text(json.dumps({"habilidades": lista}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Total: {len(lista)} -> {args.saida}", file=sys.stderr)


if __name__ == "__main__":
    main()
