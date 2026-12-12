def funcoes(codigo: bytes, base: int) -> list[int]:
    """Analisa instruções PowerPC 32 bits em codigo e retorna base e alvos de 'bl' relativo."""
    if len(codigo) % 4 != 0:
        raise ValueError("O tamanho de codigo deve ser múltiplo de 4.")

    alvos = {base}
    limite_superior = base + len(codigo)

    for i in range(0, len(codigo), 4):
        instr = int.from_bytes(codigo[i : i + 4], "big")
        opcode = (instr >> 26) & 0x3F
        aa = (instr >> 1) & 1
        lk = instr & 1

        if opcode == 18 and aa == 0 and lk == 1:
            li_raw = (instr >> 2) & 0xFFFFFF
            # Extensão de sinal para inteiro de 24 bits
            li = li_raw - 0x1000000 if (li_raw & 0x800000) else li_raw
            pc = base + i
            alvo = pc + (li * 4)

            if base <= alvo < limite_superior:
                alvos.add(alvo)

    return sorted(alvos)
