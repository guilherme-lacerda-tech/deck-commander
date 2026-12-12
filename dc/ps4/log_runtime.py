import re
from collections import defaultdict


def analisar(texto: str) -> dict:
    niveis = ['Trace', 'Debug', 'Info', 'Warning', 'Error', 'Critical']
    por_nivel = defaultdict(int)
    por_classe = defaultdict(int)
    nao_implementadas = defaultdict(int)
    linhas_invalidas = 0
    fatal = None
    keywords = ['unimplemented', 'stub', 'not implemented']

    for linha in texto.splitlines():
        linha = linha.strip()
        if not linha:
            continue

        match = re.match(r'^\[([^\]]+)\]\s+<(\w+)>\s+(.*)$', linha)
        if not match:
            linhas_invalidas += 1
            continue

        classe = match.group(1)
        nivel = match.group(2)
        resto = match.group(3)

        if nivel not in niveis:
            linhas_invalidas += 1
            continue

        por_nivel[nivel] += 1
        por_classe[classe] += 1

        funcao = None
        tokens = resto.split()
        if len(tokens) >= 2:
            funcao_token = tokens[1]
            if funcao_token.endswith(':'):
                funcao = funcao_token[:-1]

        if funcao:
            texto_lower = linha.lower()
            for kw in keywords:
                if kw in texto_lower:
                    nao_implementadas[funcao] += 1
                    break

        if nivel == 'Critical' and fatal is None:
            fatal = linha

    nao_implementadas_sorted = sorted(nao_implementadas.items(), key=lambda x: (-x[1], x[0]))

    return {
        'por_nivel': dict(por_nivel),
        'por_classe': dict(por_classe),
        'nao_implementadas': nao_implementadas_sorted,
        'fatal': fatal,
        'linhas_invalidas': linhas_invalidas
    }
