import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    from dc.acervo_ps import formato
    from dc.acervo_ps import formato
    assert formato(['Bloodborne/eboot.bin', 'Bloodborne/sce_sys/param.sfo', 'Bloodborne/sce_module/libc.prx']) == {'console': 'ps4', 'formato': 'ps4_pasta', 'raiz': 'Bloodborne'}
    assert formato(['EBOOT.BIN', 'SCE_SYS/PARAM.SFO']) == {'console': 'ps4', 'formato': 'ps4_pasta', 'raiz': ''}
    assert formato(['GoW3 [BCES00510]/PS3_GAME/USRDIR/EBOOT.BIN', 'GoW3 [BCES00510]/PS3_GAME/PARAM.SFO']) == {'console': 'ps3', 'formato': 'ps3_pasta', 'raiz': 'GoW3 [BCES00510]'}
