import os
import struct


def resumir(caminho):
    with open(caminho, 'rb') as f:
        total = os.fstat(f.fileno()).st_size

        def ler(off, n):
            if off < 0 or n < 0 or off + n > total or n > 32 * 1024 * 1024:
                raise ValueError('intervalo ELF inválido')
            f.seek(off)
            b = f.read(n)
            if len(b) != n:
                raise ValueError('ELF truncado')
            return b

        ident = ler(0, 16)
        if ident[:4] != b'\x7fELF' or ident[4] not in (1, 2) or ident[5] not in (1, 2) or ident[6] != 1:
            raise ValueError('ELF inválido')

        bits = 32 if ident[4] == 1 else 64
        e = '<' if ident[5] == 1 else '>'
        eh, ph = (52, 32) if bits == 32 else (64, 56)

        h = ler(0, eh)
        machine = struct.unpack_from(e + 'H', h, 18)[0]
        entrada, off = struct.unpack_from(e + ('II' if bits == 32 else 'QQ'), h, 24)
        ehsize, entsize, n = struct.unpack_from(e + 'HHH', h, 40 if bits == 32 else 52)

        if ehsize != eh or n == 65535 or (n and (entsize != ph or off < eh or off + n * ph > total)) or (not n and entsize not in (0, ph)):
            raise ValueError('tabela ELF inválida')

        seg = []
        for i in range(n):
            r = struct.unpack(e + ('8I' if bits == 32 else 'II6Q'), ler(off + i * ph, ph))
            if r[0] != 1:
                continue
            if bits == 32:
                _, o, v, _, fs, ms, flags, _ = r
            else:
                _, flags, o, v, _, fs, ms, _ = r
            if fs > ms or o + fs > total:
                raise ValueError('PT_LOAD inválido')
            seg.append(dict(offset=o, vaddr=v, filesz=fs, memsz=ms, flags=flags))

        return dict(bits=bits, endian='little' if e == '<' else 'big', machine=machine, entrada=entrada, segmentos=seg)
