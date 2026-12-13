def ler(texto: str) -> dict[str, str]:
    resultado = {}
    for linha in texto.splitlines():
        linha = linha.strip()
        if not linha or linha.startswith(('#', ';')) or linha.startswith('['):
            continue
        if '=' in linha:
            chave, valor = linha.split('=', 1)
            resultado[chave.strip()] = valor.strip()
    return resultado


def mesclar(texto: str, novos: dict[str, str]) -> str:
    linhas = texto.splitlines(keepends=True)
    resultado = []
    chaves_processadas = set()

    for linha in linhas:
        linha_original = linha
        linha_limpa = linha.strip()
        if not linha_limpa or linha_limpa.startswith(('#', ';')) or linha_limpa.startswith('['):
            resultado.append(linha_original)
            continue

        if '=' in linha_limpa:
            chave, valor = linha_limpa.split('=', 1)
            chave = chave.strip()
            valor = valor.strip()
            chaves_processadas.add(chave)
            if chave in novos:
                novo_valor = novos[chave]
                resultado.append(f'{chave}={novo_valor}\n')
                del novos[chave]
            else:
                resultado.append(f'{chave}={valor}\n')
        else:
            resultado.append(linha_original)

    for chave, valor in novos.items():
        resultado.append(f'{chave}={valor}\n')

    saida = ''.join(resultado)
    if not saida.endswith('\n'):
        saida += '\n'
    return saida


def perfil_deck(nivel: str) -> dict[str, str]:
    perfis = {
        'minimo': '960x540',
        'baixo': '1280x720',
        'medio': '1280x800'
    }
    if nivel not in perfis:
        raise ValueError(f"Nível inválido: {nivel}")
    return {'output_res': perfis[nivel]}
