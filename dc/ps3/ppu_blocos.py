import struct


def blocos(codigo: bytes, endereco_inicial: int) -> list[tuple[int, int]]:
    if not codigo:
        return []

    n = len(codigo)
    fim = endereco_inicial + n
    lideres = {endereco_inicial}

    for desloc in range(0, n - 3, 4):
        (word,) = struct.unpack_from(">I", codigo, desloc)
        addr = endereco_inicial + desloc
        op = word >> 26
        eh_desvio = False

        if op == 18:  # b, ba, bl, bla
            eh_desvio = True
            aa = (word >> 1) & 1
            if aa == 0:
                li = (word >> 2) & 0xFFFFFF
                if li & 0x800000:
                    li -= 0x1000000
                alvo = addr + (li << 2)
                if endereco_inicial <= alvo < fim:
                    lideres.add(alvo)
        elif op == 16:  # bc, bca, bcl, bcla
            eh_desvio = True
            aa = (word >> 1) & 1
            if aa == 0:
                bd = (word >> 2) & 0x3FFF
                if bd & 0x2000:
                    bd -= 0x4000
                alvo = addr + (bd << 2)
                if endereco_inicial <= alvo < fim:
                    lideres.add(alvo)
        elif op == 19:  # blr, blrl, bctr, bctrl
            xo = (word >> 1) & 0x1F
            bo = (word >> 21) & 0x1F
            if xo == 16 and bo == 20:
                eh_desvio = True
            elif (word & 0xFFFFFFFE) in (0x4E800020, 0x4E800420):
                eh_desvio = True

        if eh_desvio:
            proximo = addr + 4
            if proximo < fim:
                lideres.add(proximo)

    ordenados = sorted(lideres)
    resultado = []
    for i, inicio in enumerate(ordenados):
        fim_bloco = ordenados[i + 1] if i + 1 < len(ordenados) else fim
        resultado.append((inicio, fim_bloco))
    return resultado
