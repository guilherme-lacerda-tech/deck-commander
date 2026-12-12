import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    from dc.ps3.ppu_funcoes import funcoes
    import struct
    c = struct.pack('>4I', 0x48000009, 0x60000000, 0x4BFFFFF9, 0x4E800020)
    assert funcoes(c, 0x10000) == [0x10000, 0x10008]
