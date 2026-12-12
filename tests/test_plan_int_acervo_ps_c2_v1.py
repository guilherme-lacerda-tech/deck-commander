import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    from dc.acervo_port import avaliar_candidato_port
    res = avaliar_candidato_port(['PS3_GAME/USRDIR/EBOOT.BIN'], integro=True)
    assert res['console'] == 'ps3'
    assert res['formato'] == 'ps3_pasta'
    assert res['estado'] == 'aguardando_analise_port'

def test_ancora_c2():
    import pytest  # noqa: F401
    from dc.acervo_port import avaliar_candidato_port
    res = avaliar_candidato_port(['cusa00001.pkg'], integro=False)
    assert res['console'] == 'ps4'
    assert res['formato'] == 'ps4_pkg'
    assert res['estado'] == 'integridade_falhou'
