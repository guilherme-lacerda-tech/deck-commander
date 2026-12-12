import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    from dc.pkg_divididos import agrupar
    from dc.pkg_divididos import agrupar
    r = agrupar(['USRDIR/data.psarc.66601', 'USRDIR/data.psarc.66600', 'leia.txt'])
    assert r == [{'base': 'USRDIR/data.psarc', 'partes': ['USRDIR/data.psarc.66600', 'USRDIR/data.psarc.66601'], 'completo': True, 'faltando': [], 'conflito': False}]
    r = agrupar(['jogo.iso.002', 'jogo.iso.001', 'jogo.iso.003'])
    assert r[0]['base'] == 'jogo.iso' and r[0]['partes'] == ['jogo.iso.001', 'jogo.iso.002', 'jogo.iso.003'] and r[0]['completo'] is True

def test_ancora_c2():
    import pytest  # noqa: F401
    from dc.pkg_divididos import agrupar
    from dc.pkg_divididos import agrupar
    r = agrupar(['a.bin.66600', 'a.bin.66602'])
    assert r[0]['completo'] is False and r[0]['faltando'] == [1]
    r = agrupar(['x.iso.002', 'x.iso.003'])
    assert r[0]['faltando'] == [1] and r[0]['completo'] is False
