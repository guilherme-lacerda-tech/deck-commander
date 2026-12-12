def ler(texto: str) -> dict:
    resultado = {}
    for linha in texto.splitlines():
        linha = linha.strip()
        if not linha or linha.startswith(('#', ';')) or linha.startswith('['):
            continue
        if '=' in linha:
            chave, valor = linha.split('=', 1)
            resultado[chave.strip()] = valor.strip()
    return resultado


def mesclar(texto: str, novos: dict) -> str:
    linhas = texto.splitlines(keepends=True)
    resultado = []
    chaves_atuais = {}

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
            chaves_atuais[chave] = linha_original
            if chave in novos:
                novo_valor = novos[chave]
                nova_linha = f'{chave}={novo_valor}\n'
                resultado.append(nova_linha)
                del novos[chave]
            else:
                resultado.append(linha_original)
        else:
            resultado.append(linha_original)

    for chave, valor in novos.items():
        resultado.append(f'{chave}={valor}\n')

    return ''.join(resultado)


def perfil_deck(nivel: str) -> dict:
    perfis = {
        'minimo': '960x540',
        'baixo': '1280x720',
        'medio': '1280x800'
    }
    if nivel not in perfis:
        raise ValueError(f"Nível inválido: {nivel}")
    return {'output_res': perfis[nivel]}
