import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    from dc.acervo_ps import formato
    from dc.acervo_ps import formato
    assert formato(['Bloodborne/eboot.bin', 'Bloodborne/sce_sys/param.sfo', 'Bloodborne/sce_module/libc.prx']) == {'console': 'ps4', 'formato': 'ps4_pasta', 'raiz': 'Bloodborne'}
    assert formato(['EBOOT.BIN', 'SCE_SYS/PARAM.SFO']) == {'console': 'ps4', 'formato': 'ps4_pasta', 'raiz': ''}
    assert formato(['GoW3 [BCES00510]/PS3_GAME/USRDIR/EBOOT.BIN', 'GoW3 [BCES00510]/PS3_GAME/PARAM.SFO']) == {'console': 'ps3', 'formato': 'ps3_pasta', 'raiz': 'GoW3 [BCES00510]'}

def test_ancora_c2():
    import pytest  # noqa: F401
    from dc.acervo_ps import formato
    assert formato(['a/x/eboot.bin', 'b/sce_sys/param.sfo']) is None
    assert formato(['jogo/EP9000-CUSA03173-A0109.pkg']) == {'console': 'ps4', 'formato': 'ps4_pkg', 'raiz': 'jogo/EP9000-CUSA03173-A0109.pkg'}
    assert formato(['NPUB30001.pkg'])['formato'] == 'ps3_pkg'
    assert formato(['x/BLES01807.iso']) == {'console': 'ps3', 'formato': 'ps3_iso', 'raiz': 'x/BLES01807.iso'}
    assert formato(['leia.txt', 'disco.iso']) is None and formato(['outro.pkg']) is None

def test_ancora_c3():
    import pytest  # noqa: F401
    from dc.acervo_ps import formato
    from dc.acervo_ps import estado_port
    assert estado_port('ps4_pasta', True) == 'aguardando_analise_port' and estado_port('ps3_pasta', True) == 'aguardando_analise_port'
    assert estado_port('ps4_pkg', True) == 'aguardando_componentes' and estado_port('ps3_pkg', True) == 'aguardando_componentes'
    assert estado_port('ps3_iso', True) == 'aguardando_extracao' and estado_port(None, True) == 'aguardando_analise'
    assert estado_port('ps4_pasta', False) == 'integridade_falhou'
    with pytest.raises(ValueError):
        estado_port('xbox_iso', True)
