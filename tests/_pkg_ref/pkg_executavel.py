import math
from collections import Counter


def entropia(dados):
    if not dados:
        return 0.0
    n = len(dados)
    return -sum(c / n * math.log2(c / n) for c in Counter(dados).values())


def classificar(plataforma, cabecalho, amostras):
    if plataforma not in ("ps3", "ps4"):
        raise ValueError("plataforma")
    h = cabecalho[:4]
    if h == b"\x7fELF":
        fmt = "elf"
    elif plataforma == "ps4" and h == b"\x4f\x15\x3d\x1d":
        fmt = "self"
    elif plataforma == "ps3" and h == b"SCE\x00":
        fmt = "self"
    else:
        fmt = "desconhecido"
    if fmt == "desconhecido":
        return {"formato": fmt, "legivel": "indeterminado"}
    if fmt == "elf":
        return {"formato": fmt, "legivel": "claro"}
    us = [entropia(a) for a in amostras if len(a) >= 4096]
    if not us:
        leg = "indeterminado"
    elif any(e < 7.5 for e in us):
        leg = "claro"
    elif all(e >= 7.9 for e in us):
        leg = "cifrado"
    else:
        leg = "indeterminado"
    return {"formato": fmt, "legivel": leg}
