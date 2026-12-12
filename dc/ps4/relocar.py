import struct


def aplicar(imagem: bytearray, base: int, relocs: list[dict], resolver) -> int:
    """
    Aplica relocalizações ELF64 x86_64 a uma imagem em memória.
    """
    if not isinstance(imagem, bytearray):
        raise TypeError("imagem deve ser bytearray")

    # Validação prévia
    for reloc in relocs:
        if not isinstance(reloc, dict):
            raise ValueError("Reloc deve ser um dicionário")

        tipo = reloc.get('tipo', reloc.get('type'))
        offset = reloc.get('offset')

        if tipo not in (1, 6, 7, 8):
            raise ValueError(f"Tipo de relocalização desconhecido: {tipo}")

        if offset is None or not isinstance(offset, int) or offset < 0 or offset + 8 > len(imagem):
            raise ValueError(f"Offset fora dos limites da imagem: {offset}")

    nao_resolvidos = []
    aplicadas = 0

    # Fazer uma cópia para validar antes de aplicar
    imagem_copy = bytearray(imagem)

    for reloc in relocs:
        tipo = reloc.get('tipo', reloc.get('type'))
        offset = reloc.get('offset')
        addend = reloc.get('addend', 0)

        if tipo == 8:  # RELATIVE
            val = base + addend
        elif tipo in (1, 6, 7):
            simbolo = reloc.get('simbolo', reloc.get('symbol'))
            if simbolo is None:
                raise LookupError("Símbolo não especificado na relocalização")
            
            try:
                res = resolver(simbolo)
            except Exception as err:
                raise LookupError(f"Falha ao resolver símbolo '{simbolo}': {err}") from err

            if res is None:
                nao_resolvidos.append(simbolo)
                continue

            if tipo == 1:  # R_X86_64_64
                val = res + addend
            else:  # GLOB_DAT (6) e JUMP_SLOT (7)
                val = res

        packed_val = struct.pack('<Q', val & 0xFFFFFFFFFFFFFFFF)
        imagem_copy[offset:offset + 8] = packed_val
        aplicadas += 1

    if nao_resolvidos:
        raise LookupError(f"Símbolos não resolvidos: {', '.join(nao_resolvidos)}")

    # Apenas se tudo estiver OK, atualiza a imagem original
    imagem[:] = imagem_copy
    return aplicadas
