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

def test_ancora_c2():
    import pytest  # noqa: F401
    from dc.ps4.relocar import aplicar
    import struct
    im = bytearray(16)
    aplicar(im, 0, [{'offset': 0, 'tipo': 6, 'simbolo': 'g', 'addend': 99}, {'offset': 8, 'tipo': 7, 'simbolo': 'h', 'addend': 5}], {'g': 0x1111, 'h': 0x2222}.get)
    assert struct.unpack_from('<QQ', im) == (0x1111, 0x2222)

def test_ancora_c3():
    import pytest  # noqa: F401
    from dc.ps4.relocar import aplicar
    im = bytearray(24)
    with pytest.raises(LookupError) as e:
        aplicar(im, 0x1000, [{'offset': 0, 'tipo': 8, 'addend': 1}, {'offset': 8, 'tipo': 7, 'simbolo': 'zz'}, {'offset': 16, 'tipo': 1, 'simbolo': 'yy'}], {}.get)
    assert 'zz' in str(e.value) and 'yy' in str(e.value)
    assert im == bytearray(24)

def test_ancora_c4():
    import pytest  # noqa: F401
    from dc.ps4.relocar import aplicar
    im = bytearray(16)
    with pytest.raises(ValueError, match='37'):
        aplicar(im, 0, [{'offset': 0, 'tipo': 37}], {}.get)
    with pytest.raises(ValueError):
        aplicar(im, 0, [{'offset': 9, 'tipo': 8}], {}.get)
    assert im == bytearray(16)
