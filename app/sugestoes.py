"""Banco de ideias e gerador de esboço de plano de aula.

Tudo aqui é editável: acrescente as suas dinâmicas favoritas nas listas.
O gerador não usa inteligência artificial: ele monta um esqueleto com as
habilidades escolhidas e sugestões do banco, para a professora ajustar.
"""
from __future__ import annotations

import hashlib
import random

# ---------------------------------------------------------------- dinâmicas
# chave = sigla do componente (LP, MA, CI, HI, GE) ou "EI" para a Educação Infantil
DINAMICAS: dict[str, list[dict]] = {
    "LP": [
        {"nome": "Bingo de letras e sílabas", "minutos": 10,
         "descricao": "Cada criança monta uma cartela com 6 letras/sílabas. A professora sorteia e fala uma palavra; "
                      "quem tem a letra/sílaba inicial marca. Quem completar grita 'BINGO!' e lê as palavras.",
         "materiais": ["cartelas", "feijões ou tampinhas"]},
        {"nome": "Caixa surpresa das palavras", "minutos": 10,
         "descricao": "Uma caixa com objetos ou figuras. Um aluno retira, a turma fala o nome, conta as sílabas batendo "
                      "palmas e um voluntário escreve no quadro.",
         "materiais": ["caixa", "objetos ou figuras"]},
        {"nome": "Telefone sem fio das rimas", "minutos": 8,
         "descricao": "A professora fala uma palavra no ouvido do primeiro da fila; cada um repassa uma palavra que RIME "
                      "com a anterior. No final, comparamos a primeira e a última.", "materiais": []},
        {"nome": "Detetive de palavras", "minutos": 10,
         "descricao": "Em duplas, os alunos recebem um trecho de texto e uma 'missão' (achar palavras com R, com til, "
                      "com 3 sílabas...). Quem encontrar mais em 3 minutos ganha o distintivo de detetive.",
         "materiais": ["trechos de texto", "lápis de cor"]},
        {"nome": "Frase maluca", "minutos": 10,
         "descricao": "Três potes: QUEM, FEZ O QUÊ, ONDE. Cada grupo sorteia um papel de cada pote, monta a frase, "
                      "corrige a pontuação e lê em voz alta com a entonação certa.", "materiais": ["3 potes", "papéis"]},
    ],
    "MA": [
        {"nome": "Mercadinho da turma", "minutos": 15,
         "descricao": "Embalagens vazias com etiquetas de preço. Em grupos, um é o caixa e os outros compram com "
                      "dinheirinho de papel, registrando a conta.", "materiais": ["embalagens", "dinheiro de brinquedo"]},
        {"nome": "Boliche dos números", "minutos": 10,
         "descricao": "Garrafas PET numeradas. Cada aluno joga a bola e soma (ou subtrai, multiplica) os números das "
                      "garrafas derrubadas, registrando no quadro.", "materiais": ["garrafas PET", "bola"]},
        {"nome": "Corrida ao quadro", "minutos": 10,
         "descricao": "Duas filas. A professora dita uma conta ou problema; o primeiro de cada fila corre e resolve no "
                      "quadro. Acertou, ponto para a equipe.", "materiais": ["giz ou pincel"]},
        {"nome": "Número secreto", "minutos": 8,
         "descricao": "A professora pensa em um número e dá pistas ('é maior que 20', 'é par', 'tem 3 dezenas'). "
                      "A turma faz perguntas de sim/não até descobrir.", "materiais": []},
        {"nome": "Caça às formas", "minutos": 10,
         "descricao": "Em duplas, os alunos procuram na sala objetos com formas geométricas e registram em uma tabela "
                      "(objeto, forma, quantidade).", "materiais": ["prancheta ou caderno"]},
    ],
    "CI": [
        {"nome": "Caixa misteriosa dos sentidos", "minutos": 10,
         "descricao": "De olhos vendados, o aluno toca, cheira ou escuta um objeto e tenta adivinhar o que é. A turma "
                      "registra qual sentido foi usado.", "materiais": ["caixa", "venda", "objetos variados"]},
        {"nome": "Cientista por um dia", "minutos": 15,
         "descricao": "Um experimento simples ligado ao tema: a turma faz hipóteses ANTES ('o que vai acontecer?'), "
                      "observa e compara com o que pensou.", "materiais": ["materiais do experimento"]},
        {"nome": "Expedição no pátio", "minutos": 15,
         "descricao": "Com lupas (ou rolinhos de papel), os grupos observam o pátio e anotam seres vivos e elementos "
                      "não vivos que encontraram.", "materiais": ["lupas", "prancheta"]},
        {"nome": "Verdadeiro ou falso com o corpo", "minutos": 8,
         "descricao": "A professora fala uma afirmação sobre o tema; se for verdadeira, todos ficam em pé; se for "
                      "falsa, agachados. Depois explicamos as falsas.", "materiais": []},
    ],
    "HI": [
        {"nome": "Baú de memórias", "minutos": 10,
         "descricao": "A professora (ou os alunos, combinado antes) traz objetos antigos: fotos, brinquedos, "
                      "utensílios. A turma investiga: para que servia? quem usava? o que usamos hoje?",
         "materiais": ["objetos antigos ou fotos"]},
        {"nome": "Linha do tempo viva", "minutos": 10,
         "descricao": "Os alunos recebem cartões com fatos/imagens e se organizam em fila na ordem cronológica. "
                      "A turma confere e corrige.", "materiais": ["cartões com fatos"]},
        {"nome": "Entrevista com o passado", "minutos": 15,
         "descricao": "Em duplas, um faz o papel de uma pessoa de antigamente e o outro de repórter, usando perguntas "
                      "preparadas juntos.", "materiais": ["roteiro de perguntas"]},
        {"nome": "Antes e agora", "minutos": 8,
         "descricao": "A professora mostra pares de imagens (antes/agora) e os alunos dizem o que mudou e o que "
                      "permaneceu.", "materiais": ["imagens impressas ou projetadas"]},
    ],
    "GE": [
        {"nome": "Mapa da sala", "minutos": 15,
         "descricao": "Os alunos desenham a planta da sala vista de cima e localizam seus lugares, a porta e as "
                      "janelas, criando uma legenda.", "materiais": ["folhas", "lápis de cor"]},
        {"nome": "Caça ao tesouro com pistas", "minutos": 15,
         "descricao": "Pistas com referências espaciais (à direita da porta, atrás da mesa, perto da janela) levam ao "
                      "'tesouro'. Depois a turma escreve uma pista nova.", "materiais": ["pistas", "um 'tesouro'"]},
        {"nome": "Viagem imaginária", "minutos": 10,
         "descricao": "De olhos fechados, a professora narra uma viagem pelo bairro/município. Os alunos depois contam "
                      "o que 'viram': paisagens, construções, trabalhos.", "materiais": []},
        {"nome": "Onde fica?", "minutos": 8,
         "descricao": "Jogo de adivinhação com lugares conhecidos da cidade: a professora dá pistas e a turma descobre "
                      "o lugar e diz como chegar até lá.", "materiais": []},
    ],
    "EI": [
        {"nome": "Roda com fantoche", "minutos": 10,
         "descricao": "Um fantoche 'visita' a turma e conversa sobre o tema, fazendo perguntas às crianças.",
         "materiais": ["fantoche"]},
        {"nome": "Música com gestos", "minutos": 8,
         "descricao": "Cantar uma música ligada ao tema criando gestos juntos; depois cantar mais rápido e mais devagar.",
         "materiais": []},
        {"nome": "Circuito motor", "minutos": 15,
         "descricao": "Percurso com bambolês, cordas e cones: pular, rastejar, equilibrar. Pode incluir cores ou "
                      "números em cada estação.", "materiais": ["bambolês", "cordas", "cones"]},
        {"nome": "Caixa de texturas", "minutos": 10,
         "descricao": "As crianças exploram materiais (lixa, algodão, EVA, tecido) e dizem como é: macio, áspero, liso.",
         "materiais": ["materiais com texturas"]},
        {"nome": "Estátua das emoções", "minutos": 8,
         "descricao": "Ao parar a música, a professora diz uma emoção e as crianças fazem a estátua com essa expressão.",
         "materiais": ["música"]},
    ],
}

# ---------------------------------------------------------------- leitura diária
ESTRATEGIAS_LEITURA: dict[str, list[dict]] = {
    "EI": [
        {"nome": "Hora do conto com objetos", "descricao": "A professora conta a história usando objetos ou "
         "fantoches que vão saindo de uma sacola."},
        {"nome": "Leitura de imagens", "descricao": "As crianças olham as ilustrações e contam o que acham que "
         "está acontecendo antes da leitura."},
        {"nome": "Cantinho da leitura livre", "descricao": "Tapete com livros: cada criança escolhe um livro para "
         "folhear e depois mostra a ilustração preferida."},
    ],
    "ALFA": [  # 1º e 2º ano
        {"nome": "Leitura compartilhada", "descricao": "A professora lê apontando o texto (cartaz ou projetado); "
         "na segunda vez, a turma lê junto."},
        {"nome": "Leitura com previsões", "descricao": "Antes de ler, a turma observa título e capa e faz "
         "previsões; durante a leitura, a professora para e pergunta 'o que vai acontecer?'."},
        {"nome": "Leitor do dia", "descricao": "Um aluno escolhe um livro e lê (ou conta) uma parte para os colegas."},
        {"nome": "Cantinho da leitura livre", "descricao": "Cada aluno escolhe um livro da caixa de leitura."},
    ],
    "FUND": [  # 3º ao 5º ano
        {"nome": "Leitura silenciosa + roda de comentários", "descricao": "Leitura individual e, ao final, três "
         "alunos comentam o que leram."},
        {"nome": "Jogral", "descricao": "Poema ou texto dividido em partes; grupos leem em voz alta, cada um a sua."},
        {"nome": "Leitura em capítulos", "descricao": "A professora lê um capítulo por dia de um livro maior, "
         "terminando em suspense."},
        {"nome": "Indicação literária", "descricao": "Um aluno apresenta um livro que leu e convence os colegas a "
         "lerem também."},
    ],
}

PERGUNTAS_LEITURA = {
    "antes": ["Pelo título e pela capa, sobre o que vocês acham que é o texto?"],
    "durante": ["O que vocês acham que vai acontecer agora?"],
    "depois": ["Qual foi a parte de que você mais gostou? Por quê?",
               "Se você fosse o personagem, o que teria feito?"],
}


# ---------------------------------------------------------------- modelos de atividade
def _quadro(sigla: str, tema: str, palavras: list[str] | None = None) -> dict:
    t = tema or "o conteúdo da aula"
    modelos = {
        "LP": {"enunciado": "Leia as palavras e faça o que se pede:",
               "itens": [*([" – ".join(palavras)] if palavras else ["(escreva aqui as palavras da aula)"]),"a) Copie as palavras separando as sílabas.",
                         "b) Circule a letra inicial de cada palavra.",
                         "c) Escreva uma frase usando uma das palavras."]},
        "MA": {"enunciado": f"Resolva no caderno ({t}):",
               "itens": ["a) ______ + ______ = ______", "b) ______ - ______ = ______",
                         "c) Problema: invente uma situação e resolva com desenho e conta."]},
        "CI": {"enunciado": f"Responda no caderno sobre {t}:",
               "itens": ["1) O que observamos hoje?", "2) O que aconteceu no experimento/observação?",
                         "3) Desenhe o que você aprendeu."]},
        "HI": {"enunciado": f"Antes e agora: {t}",
               "itens": ["1) Como era antigamente?", "2) Como é hoje?", "3) O que mudou? O que continua igual?"]},
        "GE": {"enunciado": f"Observe e responda sobre {t}:",
               "itens": ["1) Que lugar estudamos hoje?", "2) O que existe nesse lugar?",
                         "3) Desenhe o caminho ou o mapa do lugar."]},
    }
    return modelos.get(sigla, {"enunciado": f"Registro da aula: {t}",
                               "itens": ["1) O que aprendemos hoje?", "2) Faça um desenho sobre a aula."]})


def _sem_vogais(palavra: str) -> str:
    """CARRO -> C_RR_ (a criança completa as vogais)."""
    return "".join("_" if c in "AEIOUÁÉÍÓÚÂÊÔÃÕ" else c for c in palavra.upper())


def _impressao(sigla: str, tema: str, palavras: list[str]) -> list[dict]:
    t = tema or "o conteúdo da aula"
    comum_fim = {"tipo": "desenho", "enunciado": f"Desenhe o que você mais gostou de aprender sobre {t}."}
    if sigla == "LP":
        q = [{"tipo": "completar", "enunciado": "Complete as palavras com as letras que faltam:",
              "itens": [_sem_vogais(p) for p in palavras[:4]] or ["C_S_", "B_L_", "P_T_"]},
             {"tipo": "linhas", "enunciado": "Escreva uma frase com uma das palavras.", "linhas": 3}]
        if palavras:
            q.insert(0, {"tipo": "caca_palavras", "enunciado": "Encontre as palavras no caça-palavras:",
                         "palavras": palavras})
        return q + [comum_fim]
    if sigla == "MA":
        return [{"tipo": "contas", "enunciado": "Resolva as contas:", "itens": ["___ + ___ =", "___ - ___ =",
                                                                                 "___ + ___ =", "___ - ___ ="]},
                {"tipo": "linhas", "enunciado": "Resolva o problema mostrando como pensou:", "linhas": 4},
                {"tipo": "multipla_escolha", "enunciado": "Marque a resposta correta:",
                 "opcoes": ["opção A", "opção B", "opção C"]}]
    if sigla in ("CI", "HI", "GE"):
        q = [{"tipo": "verdadeiro_falso", "enunciado": f"Marque V para verdadeiro e F para falso sobre {t}:",
              "itens": ["afirmação 1", "afirmação 2", "afirmação 3"]},
             {"tipo": "ligar", "enunciado": "Ligue cada palavra ao seu significado:",
              "coluna_a": palavras[:3] or ["palavra 1", "palavra 2", "palavra 3"],
              "coluna_b": ["significado", "significado", "significado"]},
             {"tipo": "linhas", "enunciado": f"Explique com suas palavras: o que você aprendeu sobre {t}?",
              "linhas": 4}]
        if palavras:
            q.append({"tipo": "caca_palavras", "enunciado": "Encontre as palavras:", "palavras": palavras})
        return q + [comum_fim]
    # Educação Infantil e outros
    return [{"tipo": "desenho", "enunciado": f"Desenhe e pinte: {t}."},
            {"tipo": "multipla_escolha", "enunciado": "Pinte a figura correta:",
             "opcoes": ["figura 1", "figura 2", "figura 3"]}]


# ---------------------------------------------------------------- gerador
def _grupo_leitura(ano_escolar: str) -> str:
    a = ano_escolar.upper()
    if a.startswith("EI"):
        return "EI"
    return "ALFA" if a.strip("º°ª ") in ("1", "2") else "FUND"


def _sorteio(*chaves) -> random.Random:
    semente = hashlib.sha1("|".join(map(str, chaves)).encode()).hexdigest()
    return random.Random(int(semente[:8], 16))


def _objetivo(descricao: str) -> str:
    return descricao.rstrip(".").split(",")[0] if len(descricao) > 140 else descricao.rstrip(".")


def gerar_esboco(habilidades: list[dict], data: str, turma: str, ano_escolar: str, tema: str = "",
                 palavras_chave: list[str] | None = None, minutos_leitura: int | None = None,
                 duracao_min: int = 60) -> dict:
    """Monta um plano de aula inicial a partir das habilidades escolhidas."""
    palavras = [p.strip().upper() for p in (palavras_chave or []) if p.strip()]
    ei = ano_escolar.upper().startswith("EI")
    sigla = "EI" if ei else (habilidades[0]["componente_sigla"] if habilidades else "LP")
    componente = habilidades[0]["componente"] if habilidades else ""
    rnd = _sorteio(data, turma, *[h["codigo"] for h in habilidades])

    dinamica = rnd.choice(DINAMICAS.get(sigla, DINAMICAS["LP"]))
    estrategia = rnd.choice(ESTRATEGIAS_LEITURA[_grupo_leitura(ano_escolar)])
    min_leitura = minutos_leitura or (10 if ei else 15)
    min_fechamento = 5
    restante = max(duracao_min - min_leitura - dinamica["minutos"] - min_fechamento, 20)

    if ei:
        etapas = [
            {"titulo": "Momento da leitura", "minutos": min_leitura, "descricao": estrategia["descricao"]},
            {"titulo": f"Brincadeira: {dinamica['nome']}", "minutos": dinamica["minutos"],
             "descricao": dinamica["descricao"]},
            {"titulo": "Exploração e vivência", "minutos": restante // 2,
             "descricao": f"Propor experiências concretas sobre {tema or 'o tema'} em pequenos grupos."},
            {"titulo": "Registro (folha)", "minutos": restante - restante // 2,
             "descricao": "Registro com desenho, colagem ou pintura na folha impressa."},
            {"titulo": "Roda de conversa final", "minutos": min_fechamento,
             "descricao": "O que fizemos hoje? Do que mais gostamos?"},
        ]
    else:
        terco = restante // 3
        etapas = [
            {"titulo": "Momento da leitura", "minutos": min_leitura, "descricao": estrategia["descricao"]},
            {"titulo": f"Dinâmica: {dinamica['nome']}", "minutos": dinamica["minutos"],
             "descricao": dinamica["descricao"]},
            {"titulo": "Explicação com exemplos", "minutos": terco,
             "descricao": f"Conversa sobre {tema or 'o conteúdo'} levantando o que a turma já sabe; "
                          "exemplos no quadro com participação dos alunos."},
            {"titulo": "Atividade do quadro (cópia no caderno)", "minutos": terco,
             "descricao": "Alunos copiam e resolvem no caderno; professora circula atendendo."},
            {"titulo": "Atividade impressa", "minutos": restante - 2 * terco,
             "descricao": "Folha colada no caderno; correção coletiva."},
            {"titulo": "Fechamento", "minutos": min_fechamento,
             "descricao": "Cada aluno diz uma coisa que aprendeu hoje (pode ser em uma palavra)."},
        ]

    titulo = tema or (habilidades[0]["descricao"][:60] + "…" if habilidades else "Plano de aula")
    quadro = _quadro(sigla, tema, palavras)
    if ei:
        quadro = {"enunciado": "Registro coletivo (a professora escreve, as crianças ditam)",
                  "itens": [f"O que aprendemos sobre {tema or 'o tema'}:", "_______________________"]}

    return {
        "data": data,
        "turma": turma,
        "ano_escolar": ano_escolar,
        "componente": componente,
        "titulo": titulo,
        "tema": tema,
        "duracao_min": duracao_min,
        "habilidades": [h["codigo"] for h in habilidades],
        "objetivos": [_objetivo(h["descricao"]) for h in habilidades],
        "leitura": {
            "minutos": min_leitura,
            "estrategia": estrategia["nome"],
            "descricao": estrategia["descricao"],
            "texto": "",  # título do livro/texto: a professora preenche
            "perguntas": [*PERGUNTAS_LEITURA["antes"], *PERGUNTAS_LEITURA["durante"], *PERGUNTAS_LEITURA["depois"]],
        },
        "dinamica": dinamica,
        "desenvolvimento": etapas,
        "atividade_quadro": {**quadro, "caixa_alta": ei or ano_escolar.strip("º°ª ") == "1"},
        "atividade_impressao": {
            "titulo": tema or componente or "Atividade",
            "instrucoes": "Leia com atenção e capriche!",
            "questoes": _impressao(sigla, tema, palavras),
        },
        "palavras_chave": palavras,
        "recursos": sorted({*dinamica.get("materiais", []), "quadro", "folha impressa", "livro para a leitura"}),
        "avaliacao": "Observação da participação na dinâmica e na leitura; correção das atividades do caderno "
                     "e da folha; registro de quem precisa de retomada.",
        "observacoes": "",
    }
