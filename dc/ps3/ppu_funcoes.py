import struct


def funcoes(codigo: bytes, base: int) -> list[int]:
    """Descoberta de inícios de função em código PPU (PowerPC 32-bit)."""
    if len(codigo) % 4 != 0:
        raise ValueError("Tamanho do código deve ser múltiplo de 4 bytes.")

    alvos = {base}
    limite_superior = base + len(codigo)

    for offset in range(0, len(codigo), 4):
        (instr,) = struct.unpack_from(">I", codigo, offset)

        opcode = (instr >> 26) & 0x3F
        aa = (instr >> 1) & 1
        lk = instr & 1

        if opcode == 18 and aa == 0 and lk == 1:
            li_raw = (instr >> 2) & 0xFFFFFF
            li = li_raw - 0x1000000 if (li_raw & 0x800000) else li_raw
            alvo = (base + offset) + (li << 2)

            if base <= alvo < limite_superior:
                alvos.add(alvo)

    return sorted(alvos)
