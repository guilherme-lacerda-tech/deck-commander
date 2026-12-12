def registros(tabela: bytes) -> list[dict]:
    if len(tabela) != 4096:
        raise ValueError("Tabela inválida")
    if len(tabela) < 4096:
        raise ValueError("Tabela truncada")
    result = []
    for i in range(64):
        base = i * 64
        if base + 64 > len(tabela):
            raise ValueError("Tabela truncada")
        r = tabela[base:base + 64]
        flags = r[40]
        if flags & 63 == 0:
            continue
        if flags & 63 > 40:
            raise ValueError("n inválido")
        nome_len = flags & 63
        nome = r[:nome_len].decode('utf-8', errors='strict')
        if not nome:
            raise ValueError("Nome vazio")
        if '/' in nome or '\\' in nome or ':' in nome or '\0' in nome or nome == '.' or nome == '..':
            raise ValueError("Nome inválido")
        bloco = int.from_bytes(r[47:50], 'little')
        pai = int.from_bytes(r[50:52], 'big')
        tamanho = int.from_bytes(r[52:56], 'big')
        if pai > 65535:
            raise ValueError("Pai inválido")
        if tamanho > 100000:
            raise ValueError("Tamanho inválido")
        result.append({
            'indice': i,
            'nome': nome,
            'diretorio': bool(flags & 128),
            'tamanho': tamanho,
            'bloco': bloco,
            'pai': pai
        })
    return result
