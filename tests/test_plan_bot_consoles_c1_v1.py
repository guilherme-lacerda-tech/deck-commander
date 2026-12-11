import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    from dc.bot_consoles import responder
    from dc.bot_consoles import responder
    r = responder('ps4', [], {'ps4_build': 'compilando'})
    assert 'PS4' in r['texto'] and 'compilando' in r['texto'] and r['acao'] is None
    r = responder('ps4', ['status'], {'ps4_build': 'falhou', 'ps4_erro': 'xbyak.h ausente', 'ps4_nivel': 'baixo'})
    assert 'falhou' in r['texto'] and 'xbyak.h ausente' in r['texto'] and 'baixo' in r['texto']
    assert 'não iniciado' in responder('ps4', [], {})['texto'] and 'port compilado' in responder('ps4', [], {'ps4_build': 'pronto'})['texto']
