import struct


def aplicar(imagem: bytearray, base: int, relocs: list[dict], resolver) -> int:
    """
    Aplica relocalizações ELF64 x86_64 a uma imagem em memória.
    """
    if not isinstance(imagem, bytearray):
        raise TypeError("imagem deve ser bytearray")

    updates = []

    for reloc in relocs:
        if not isinstance(reloc, dict):
            raise ValueError("Reloc deve ser um dicionário")

        tipo = reloc.get('tipo', reloc.get('type'))
        offset = reloc.get('offset')

        if tipo not in (1, 6, 7, 8):
            raise ValueError(f"Tipo de relocalização desconhecido: {tipo}")

        if offset is None or not isinstance(offset, int) or offset < 0 or offset + 8 > len(imagem):
            raise ValueError(f"Offset fora dos limites da imagem: {offset}")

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
                raise LookupError(f"Símbolo não resolvido: '{simbolo}'")

            if tipo == 1:  # R_X86_64_64
                val = res + addend
            else:  # GLOB_DAT (6) e JUMP_SLOT (7)
                val = res

        packed_val = struct.pack('<Q', val & 0xFFFFFFFFFFFFFFFF)
        updates.append((offset, packed_val))

    for offset, packed_val in updates:
        imagem[offset:offset + 8] = packed_val

    return len(relocs)
