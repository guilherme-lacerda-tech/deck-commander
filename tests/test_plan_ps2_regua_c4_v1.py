import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    from dc.ps2.regua_emulador import comparar
    EMU = {'escala': 2, 'fps_medio': 60.0, 'low_1pct': 55.0, 'duracao_s': 120.0, 'cena': 'navio'}
    assert comparar(dict(EMU, escala=3, low_1pct=56.0), EMU) == {'veredito': 'aprovado', 'motivos': []}

def test_ancora_c2():
    import pytest  # noqa: F401
    from dc.ps2.regua_emulador import comparar
    EMU = {'escala': 2, 'fps_medio': 60.0, 'low_1pct': 55.0, 'duracao_s': 120.0, 'cena': 'navio'}
    r = comparar(dict(EMU, escala=1, fps_medio=50.0), EMU)
    assert r['veredito'] == 'reprovado' and len(r['motivos']) == 2
    assert comparar(dict(EMU, low_1pct=50.0), EMU)['veredito'] == 'reprovado'

def test_ancora_c3():
    import pytest  # noqa: F401
    from dc.ps2.regua_emulador import comparar
    EMU = {'escala': 2, 'fps_medio': 60.0, 'low_1pct': 55.0, 'duracao_s': 120.0, 'cena': 'navio'}
    assert comparar(dict(EMU, cena='menu'), EMU)['veredito'] == 'invalido'
    assert comparar(EMU, dict(EMU, duracao_s=30.0))['veredito'] == 'invalido'

def test_ancora_c4():
    import pytest  # noqa: F401
    from dc.ps2.regua_emulador import comparar
    EMU = {'escala': 2, 'fps_medio': 60.0, 'low_1pct': 55.0, 'duracao_s': 120.0, 'cena': 'navio'}
    with pytest.raises(ValueError):
        comparar({'escala': 2}, EMU)
    with pytest.raises(ValueError):
        comparar(dict(EMU, fps_medio='60'), EMU)
