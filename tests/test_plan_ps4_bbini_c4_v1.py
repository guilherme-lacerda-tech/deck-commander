import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    from dc.ps4.bbport_ini import mesclar
    from dc.ps4.bbport_ini import ler
    assert ler('# c\n[geral]\noutput_res = 1920x1080\n; x\nfoo=1\nfoo=2\n\n') == {'output_res': '1920x1080', 'foo': '2'}

def test_ancora_c2():
    import pytest  # noqa: F401
    from dc.ps4.bbport_ini import mesclar
    t = '# meu ini\noutput_res = 1920x1080\nvsync=1\n'
    assert mesclar(t, {'output_res': '960x540'}) == '# meu ini\noutput_res=960x540\nvsync=1\n'

def test_ancora_c3():
    import pytest  # noqa: F401
    from dc.ps4.bbport_ini import mesclar
    assert mesclar('a=1', {'b': '2', 'c': '3'}) == 'a=1\nb=2\nc=3\n'
    assert mesclar('', {'x': 'y'}) == 'x=y\n'

def test_ancora_c4():
    import pytest  # noqa: F401
    from dc.ps4.bbport_ini import mesclar
    from dc.ps4.bbport_ini import perfil_deck
    assert perfil_deck('minimo') == {'output_res': '960x540'} and perfil_deck('baixo') == {'output_res': '1280x720'}
    with pytest.raises(ValueError):
        perfil_deck('ultra')
