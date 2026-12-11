import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    from dc.ps2.regua_emulador import comparar
    EMU = {'escala': 2, 'fps_medio': 60.0, 'low_1pct': 55.0, 'duracao_s': 120.0, 'cena': 'navio'}
    assert comparar(dict(EMU, escala=3, low_1pct=56.0), EMU) == {'veredito': 'aprovado', 'motivos': []}
