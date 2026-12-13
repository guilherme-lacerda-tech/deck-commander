import re

try:
    from .ps2_gs_swizzle import _BT4, _CT4
except ImportError:
    from dc.ps2_gs_swizzle import _BT4, _CT4


def variaveis(perfil):
    s = perfil.get('serial')
    e = perfil.get('escala')
    t = perfil.get('texturas')
    if (
        str(perfil.get('plataforma')).lower() != 'ps2'
        or perfil.get('gs') != 'pcsx2'
        or type(e) is not int
        or not 1 <= e <= 8
        or not isinstance(t, str)
        or not t.strip()
        or not isinstance(s, str)
        or not re.fullmatch(r'[A-Z]{4}(?:_[0-9]{3}\.[0-9]{2}|-[0-9]{5})', s)
    ):
        raise ValueError('perfil GS inválido')
    return dict(
        PS2_GS='pcsx2',
        PS2_SCALE=str(e),
        PS2_PCSX2GS_SERIAL=s.replace('_', '-').replace('.', ''),
        PS2_PCSX2GS_TEX=t,
    )


def extrair_pixels_lineares(buffer: bytes, largura: int, altura: int, formato: str) -> bytes:
    """Converte textura PSMT4 swizzled em ordem linear de pixels (1 byte por pixel)."""
    if formato != "PSMT4":
        raise ValueError("Formato não suportado")
    if largura <= 0 or altura <= 0:
        raise ValueError("Dimensões inválidas")
    esperado = (largura * altura) // 2
    if len(buffer) != esperado:
        raise ValueError("Tamanho do buffer incorreto para as dimensões fornecidas")

    bw = max(1, largura // 64)
    pages_per_row = max(1, bw // 2)

    raw_offsets = []
    for y in range(altura):
        for x in range(largura):
            pagina = (y // 128) * pages_per_row + (x // 128)
            bloco = _BT4[(y % 128) // 16][(x % 128) // 32]
            nibble = (pagina * 32 + bloco) * 512 + _CT4[y % 16][x % 32]
            raw_offsets.append(nibble)

    sorted_offsets = sorted(set(raw_offsets))
    rank_map = {off: i for i, off in enumerate(sorted_offsets)}

    saida = bytearray(largura * altura)
    for i, off in enumerate(raw_offsets):
        idx = rank_map[off]
        valor = buffer[idx >> 1]
        saida[i] = (valor >> 4) if (idx & 1) else (valor & 15)

    return bytes(saida)
