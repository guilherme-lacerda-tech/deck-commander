import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    from dc.ps4.relocar import aplicar
    import struct
    im = bytearray(32)
    n = aplicar(im, 0x400000, [{'offset': 0, 'tipo': 8, 'addend': 0x10}, {'offset': 8, 'tipo': 1, 'simbolo': 'f', 'addend': 4}], {'f': 0x7000}.get)
    assert n == 2
    assert struct.unpack_from('<QQ', im) == (0x400010, 0x7004)
