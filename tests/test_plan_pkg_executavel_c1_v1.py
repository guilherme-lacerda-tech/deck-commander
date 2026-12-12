import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    from dc.pkg_executavel import classificar
    from dc.pkg_executavel import entropia
    assert entropia(b'') == 0.0 and entropia(b'aaaa') == 0.0
    assert abs(entropia(bytes(range(256)) * 16) - 8.0) < 1e-9
    assert abs(entropia(b'ab' * 100) - 1.0) < 1e-9
