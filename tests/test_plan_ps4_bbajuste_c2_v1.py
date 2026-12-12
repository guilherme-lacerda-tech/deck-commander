import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    from dc.ps4.ajuste_deck import recomendar
    r = recomendar('[GPU] Texture cache: memory pressure, 900 MB (CRITICAL)\n', 'medio')
    assert r['nivel'] == 'baixo' and 'memoria' in r['motivo']
    assert recomendar('x VK_ERROR_OUT_OF_DEVICE_MEMORY y', 'baixo')['nivel'] == 'minimo'
    assert recomendar('Texture cache: memory pressure, 100 MB (low)', 'medio', 40.0)['nivel'] == 'medio'

def test_ancora_c2():
    import pytest  # noqa: F401
    from dc.ps4.ajuste_deck import recomendar
    assert recomendar('', 'medio', 20.0)['nivel'] == 'baixo' and 'fps' in recomendar('', 'medio', 20.0)['motivo']
    assert recomendar('', 'baixo', 30.0) == {'nivel': 'baixo', 'motivo': 'ok'}
    assert recomendar('', 'baixo')['nivel'] == 'baixo'
