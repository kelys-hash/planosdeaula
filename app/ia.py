"""Geração de aulas com o Claude (API da Anthropic).

Precisa da sua chave da API (crie em https://console.anthropic.com → API Keys),
na variável de ambiente ANTHROPIC_API_KEY ou colada no arquivo dados/chave_claude.txt.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

MODELO = os.environ.get("PLANOS_MODELO_IA", "claude-opus-5-5")
ESFORCO = os.environ.get("PLANOS_ESFORCO_IA", "medium")  # low | medium | high


class IAIndisponivel(RuntimeError):
    pass


# ------------------------------------------------------------------ formato da resposta
class Leitura(BaseModel):
    texto: str = Field(description="Título e autor do livro sugerido, ou 'Texto original: <título>'")
    texto_original: str = Field(description="Texto curto escrito por você para ler com a turma, ou '' se indicou um livro")
    estrategia: str
    descricao: str = Field(description="Como conduzir o momento da leitura, passo a passo")
    minutos: int
    perguntas: list[str]


class Dinamica(BaseModel):
    nome: str
    descricao: str
    minutos: int
    materiais: list[str]


class Etapa(BaseModel):
    minutos: int
    titulo: str
    descricao: str


class AtividadeQuadro(BaseModel):
    enunciado: str
    itens: list[str] = Field(description="Cada linha que vai no quadro, exatamente como os alunos copiam")


class Questao(BaseModel):
    tipo: Literal["linhas", "desenho", "multipla_escolha", "verdadeiro_falso", "completar", "contas", "ligar",
                  "caca_palavras"]
    enunciado: str
    itens: list[str] | None = Field(None, description="verdadeiro_falso, completar e contas")
    opcoes: list[str] | None = Field(None, description="multipla_escolha")
    palavras: list[str] | None = Field(None, description="caca_palavras: MAIÚSCULAS, sem espaço, até 10 letras")
    coluna_a: list[str] | None = Field(None, description="ligar: coluna da esquerda")
    coluna_b: list[str] | None = Field(None, description="ligar: respostas NA MESMA ORDEM da coluna_a (o sistema embaralha)")
    linhas: int | None = Field(None, description="linhas: quantas linhas para a resposta")


class AtividadeImpressao(BaseModel):
    titulo: str
    instrucoes: str
    questoes: list[Questao]


class AulaIA(BaseModel):
    titulo: str
    objetivos: list[str]
    leitura: Leitura
    dinamica: Dinamica
    desenvolvimento: list[Etapa]
    atividade_quadro: AtividadeQuadro
    atividade_impressao: AtividadeImpressao
    gabarito: list[str] = Field(description="Respostas esperadas de cada questão da folha, na ordem")
    recursos: list[str]
    avaliacao: str
    adaptacoes: str = Field(description="Sugestões para alunos com dificuldade ou com deficiência e para quem termina antes")


# ------------------------------------------------------------------ prompt
SISTEMA = """Você é uma coordenadora pedagógica experiente que ajuda uma professora de escola pública \
do Rio Grande do Sul (Caxias do Sul) a planejar aulas da Educação Infantil ao 5º ano, seguindo a BNCC, \
o Referencial Curricular Gaúcho e o Documento Orientador de Caxias do Sul.

Como a professora trabalha:
- Toda aula começa com um momento de leitura, para formar leitores.
- As aulas devem ser divertidas e dinâmicas, com uma brincadeira ou dinâmica que movimente a turma.
- Há uma atividade que os alunos COPIAM DO QUADRO para o caderno e uma ATIVIDADE IMPRESSA (folha A4).

Ao planejar:
- Trabalhe de verdade o conteúdo das habilidades informadas. As questões precisam ter conteúdo real \
(palavras, contas, frases, afirmações), nunca espaços como "afirmação 1" ou "opção A".
- Adeque à idade. Educação Infantil: nada de cópia; o "quadro" é um registro coletivo que a professora \
escreve, e a folha usa desenho, pintura, ligar figuras e poucas palavras. 1º ano: frases curtas, letra \
de forma, no máximo 5 itens no quadro. 2º ano: cópia curta. 3º ao 5º ano: cópia e questões mais longas.
- A cópia do quadro deve caber em uma página de caderno e levar no máximo 15 minutos.
- A folha deve caber em uma ou duas páginas A4: de 3 a 6 questões, variando os tipos. Para \
"caca_palavras", use de 4 a 8 palavras em MAIÚSCULAS, sem espaços, com até 10 letras. Para "ligar", \
dê coluna_b na mesma ordem da coluna_a.
- Na leitura, indique apenas livros infantis brasileiros muito conhecidos, com o autor correto. Se \
não tiver certeza de que o livro existe, escreva você mesma um texto curto e original em texto_original.
- Use contextos próximos das crianças: a escola, a família, o bairro, a cidade, a Serra Gaúcha.
- A soma dos minutos do desenvolvimento deve ser igual à duração da aula, e a primeira etapa é a leitura.
- Escreva em português do Brasil, com linguagem clara e prática para a professora."""


def _descrever_ano(ano_escolar: str) -> str:
    a = ano_escolar.upper()
    nomes = {"EI01": "Educação Infantil, bebês (0 a 1 ano e 6 meses)",
             "EI02": "Educação Infantil, crianças bem pequenas (1 ano e 7 meses a 3 anos e 11 meses)",
             "EI03": "Educação Infantil, crianças pequenas (4 a 5 anos e 11 meses, Pré-escola)"}
    return nomes.get(a, f"{a.strip('º°ª ')}º ano do Ensino Fundamental")


def montar_pedido(habilidades: list[dict], ano_escolar: str, tema: str, palavras_chave: list[str],
                  minutos_leitura: int | None, duracao_min: int, orientacoes: str) -> str:
    linhas = [f"Turma: {_descrever_ano(ano_escolar)}", f"Duração da aula: {duracao_min} minutos"]
    if minutos_leitura:
        linhas.append(f"Momento da leitura: {minutos_leitura} minutos")
    if tema:
        linhas.append(f"Tema: {tema}")
    if palavras_chave:
        linhas.append(f"Palavras-chave que devem aparecer: {', '.join(palavras_chave)}")
    linhas.append("\nHabilidades a desenvolver:")
    for h in habilidades:
        linhas.append(f"- ({h['codigo']}) [{h['componente']} | {h['origem']}] {h['descricao']}")
    if orientacoes:
        linhas.append(f"\nOrientações da professora: {orientacoes}")
    linhas.append("\nPlaneje a aula completa.")
    return "\n".join(linhas)


# ------------------------------------------------------------------ chamada
ARQUIVO_CHAVE = Path(__file__).resolve().parent.parent / "dados" / "chave_claude.txt"


def _chave_do_arquivo() -> str | None:
    """Alternativa simples à variável de ambiente: colar a chave em dados/chave_claude.txt."""
    if os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"):
        return None
    if ARQUIVO_CHAVE.exists():
        chave = ARQUIVO_CHAVE.read_text(encoding="utf-8").strip()
        return chave or None
    return None


def disponivel() -> bool:
    return bool(os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN")
                or _chave_do_arquivo())


def gerar_aula(pedido_texto: str, cliente=None) -> AulaIA:
    import anthropic

    if cliente is None:
        if not disponivel():
            raise IAIndisponivel("Coloque a sua chave da API do Claude no arquivo dados/chave_claude.txt "
                                 "(ou na variável ANTHROPIC_API_KEY) e reinicie o sistema.")
        chave = _chave_do_arquivo()
        cliente = anthropic.Anthropic(api_key=chave) if chave else anthropic.Anthropic()

    try:
        resposta = cliente.beta.messages.parse(
            model=MODELO,
            max_tokens=16000,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",  # se o modelo recusar por engano, outro modelo tenta
            output_config={"effort": ESFORCO},
            system=[{"type": "text", "text": SISTEMA, "cache_control": {"type": "ephemeral"}}],
            messages=[{"role": "user", "content": pedido_texto}],
            output_format=AulaIA,
        )
    except anthropic.AuthenticationError:
        raise IAIndisponivel("A chave da API do Claude é inválida. Confira a ANTHROPIC_API_KEY.")
    except anthropic.PermissionDeniedError:
        raise IAIndisponivel("A chave da API não tem permissão para usar o modelo. Confira a conta no console.")
    except anthropic.RateLimitError:
        raise IAIndisponivel("Muitos pedidos ao Claude agora. Espere um minuto e tente de novo.")
    except anthropic.APIConnectionError:
        raise IAIndisponivel("Sem conexão com o Claude. Verifique a internet.")
    except anthropic.APIStatusError as e:
        raise IAIndisponivel(f"O Claude respondeu com erro ({e.status_code}). Tente de novo em instantes.")

    if resposta.stop_reason == "refusal":
        raise IAIndisponivel("O Claude não gerou esta aula. Tente reformular o tema ou as orientações.")
    if resposta.stop_reason == "max_tokens" or resposta.parsed_output is None:
        raise IAIndisponivel("A resposta do Claude veio incompleta. Tente de novo (ou diminua as orientações).")
    return resposta.parsed_output


def aula_para_plano(aula: AulaIA, habilidades: list[dict], data: str, turma: str, ano_escolar: str,
                    tema: str, duracao_min: int) -> dict:
    """Converte a resposta do Claude no formato de plano do sistema."""
    questoes = [q.model_dump(exclude_none=True) for q in aula.atividade_impressao.questoes]
    palavras = sorted({p for q in questoes for p in q.get("palavras", [])})
    leitura = aula.leitura.model_dump()
    ei = ano_escolar.upper().startswith("EI")
    return {
        "data": data,
        "turma": turma,
        "ano_escolar": ano_escolar,
        "componente": habilidades[0]["componente"] if habilidades else "",
        "titulo": aula.titulo,
        "tema": tema,
        "duracao_min": duracao_min,
        "habilidades": [h["codigo"] for h in habilidades],
        "objetivos": aula.objetivos,
        "leitura": leitura,
        "dinamica": aula.dinamica.model_dump(),
        "desenvolvimento": [e.model_dump() for e in aula.desenvolvimento],
        "atividade_quadro": {**aula.atividade_quadro.model_dump(),
                             "caixa_alta": ei or ano_escolar.strip("º°ª ") == "1"},
        "atividade_impressao": {"titulo": aula.atividade_impressao.titulo,
                                "instrucoes": aula.atividade_impressao.instrucoes, "questoes": questoes},
        "gabarito": aula.gabarito,
        "palavras_chave": palavras,
        "recursos": aula.recursos,
        "avaliacao": aula.avaliacao,
        "adaptacoes": aula.adaptacoes,
        "observacoes": "",
        "gerado_por": f"Claude ({MODELO})",
    }
