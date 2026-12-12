import math
from collections import Counter

def entropia(dados: bytes) -> float:
    if not dados:
        return 0.0
    counter = Counter(dados)
    total = len(dados)
    entropy = 0.0
    for count in counter.values():
        prob = count / total
        if prob > 0:
            entropy -= prob * math.log2(prob)
    return entropy

def classificar(plataforma: str, cabecalho: bytes, amostras: list[bytes]) -> dict[str, str]:
    if plataforma not in ('ps3', 'ps4'):
        raise ValueError("Plataforma deve ser 'ps3' ou 'ps4'")
    
    formato = 'desconhecido'
    if cabecalho.startswith(b'\x7fELF'):
        formato = 'elf'
    elif plataforma == 'ps4' and cabecalho.startswith(b'\x4f\x15\x3d\x1d'):
        formato = 'self'
    elif plataforma == 'ps3' and cabecalho.startswith(b'SCE\x00'):
        formato = 'self'

    legivel = 'indeterminado'
    if formato == 'elf':
        legivel = 'claro'
    elif formato == 'self':
        valid_samples = [s for s in amostras if len(s) >= 4096]
        if not valid_samples:
            legivel = 'indeterminado'
        else:
            entropias = [entropia(s) for s in valid_samples]
            if any(e < 7.5 for e in entropias):
                legivel = 'claro'
            elif all(e >= 7.9 for e in entropias):
                legivel = 'cifrado'
            else:
                legivel = 'indeterminado'

    return {'formato': formato, 'legivel': legivel}
