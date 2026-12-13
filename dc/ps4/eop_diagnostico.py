def analisar(words: list[int]) -> list[dict]:
    if not isinstance(words, list):
        raise ValueError("words deve ser uma lista")
    for w in words:
        if type(w) is not int or not (0 <= w <= 0xffffffff):
            raise ValueError("elemento inválido")

    resultado = []
    i = 0
    n = len(words)
    while i < n:
        header = words[i]
        if (header >> 30) & 3 != 3:
            raise ValueError("cabeçalho PM4 type-3 inválido")
        body_len = ((header >> 16) & 0x3fff) + 1
        if i + 1 + body_len > n:
            raise ValueError("pacote truncado")
        opcode = (header >> 8) & 0xff
        if opcode == 0x47:
            if body_len != 5:
                raise ValueError("opcode 0x47 exige corpo de 5 palavras")
            event_control = words[i + 1]
            address_lo = words[i + 2]
            data_control = words[i + 3]
            data_lo = words[i + 4]
            data_hi = words[i + 5]
            resultado.append({
                'indice': i,
                'evento': event_control & 63,
                'indice_evento': (event_control >> 8) & 15,
                'endereco': address_lo | ((data_control & 65535) << 32),
                'interrupcao': (data_control >> 24) & 3,
                'selecao_dado': (data_control >> 29) & 7,
                'dado': data_lo | (data_hi << 32)
            })
        i += 1 + body_len
    return resultado
