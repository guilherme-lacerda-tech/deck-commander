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
    chaves_existentes = set()

    for linha in linhas:
        linha_original = linha
        linha = linha.strip()
        if not linha or linha.startswith(('#', ';')) or linha.startswith('['):
            resultado.append(linha_original)
            continue
        if '=' in linha:
            chave, _ = linha.split('=', 1)
            chave = chave.strip()
            if chave in novos:
                nova_linha = f"{chave}={novos[chave]}"
                resultado.append(nova_linha + '\n')
                chaves_existentes.add(chave)
            else:
                resultado.append(linha_original)
        else:
            resultado.append(linha_original)

    for chave, valor in novos.items():
        if chave not in chaves_existentes:
            resultado.append(f"{chave}={valor}\n")

    return ''.join(resultado)


def perfil_deck(nivel: str) -> dict:
    perfis = {
        'minimo': '960x540',
        'baixo': '1280x720',
        'medio': '1280x800'
    }
    if nivel not in perfis:
        raise ValueError
    return {'output_res': perfis[nivel]}
