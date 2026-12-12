import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    from dc.pkg_executavel import classificar
    from dc.pkg_executavel import entropia
    assert entropia(b'') == 0.0 and entropia(b'aaaa') == 0.0
    assert abs(entropia(bytes(range(256)) * 16) - 8.0) < 1e-9
    assert abs(entropia(b'ab' * 100) - 1.0) < 1e-9

def test_ancora_c2():
    import pytest  # noqa: F401
    from dc.pkg_executavel import classificar
    from dc.pkg_executavel import classificar
    assert classificar('ps4', b'\x7fELF\x02\x01', []) == {'formato': 'elf', 'legivel': 'claro'}
    assert classificar('ps3', b'\x7fELF', []) == {'formato': 'elf', 'legivel': 'claro'}
    assert classificar('ps4', b'SCE\x00', [])['formato'] == 'desconhecido'
    assert classificar('ps3', b'\x4f\x15\x3d\x1d', []) == {'formato': 'desconhecido', 'legivel': 'indeterminado'}
    try:
        classificar('psp', b'\x7fELF', [])
    except ValueError:
        pass
    else:
        raise AssertionError
