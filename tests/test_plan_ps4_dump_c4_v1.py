import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    from dc.ps4.dump_valida import classificar
    r = classificar({'eboot.bin': b'\x7fELF\x02\x01', 'sce_sys/param.sfo': b'\x00PSF'}, {'eboot.bin': 10, 'sce_sys/param.sfo': 5})
    assert (r['estado'], r['eboot'], r['faltando']) == ('decifrado', 'elf', [])

def test_ancora_c2():
    import pytest  # noqa: F401
    from dc.ps4.dump_valida import classificar
    r = classificar({'eboot.bin': b'\x4f\x15\x3d\x1d\x00', 'sce_sys/param.sfo': b'\x00PSF'}, {'eboot.bin': 10, 'sce_sys/param.sfo': 5})
    assert (r['estado'], r['eboot']) == ('cifrado', 'self')

def test_ancora_c3():
    import pytest  # noqa: F401
    from dc.ps4.dump_valida import classificar
    r = classificar({'eboot.bin': b'\x7fELF'}, {'eboot.bin': 10})
    assert (r['estado'], r['eboot'], r['faltando']) == ('incompleto', 'elf', ['sce_sys/param.sfo'])
    r = classificar({'eboot.bin': b'\x7fELF', 'sce_sys/param.sfo': b'\x00PSF'}, {'eboot.bin': 10, 'sce_sys/param.sfo': 0})
    assert r['faltando'] == ['sce_sys/param.sfo'] and r['estado'] == 'incompleto'
    r = classificar({}, {})
    assert (r['eboot'], r['faltando']) == ('ausente', ['eboot.bin', 'sce_sys/param.sfo'])

def test_ancora_c4():
    import pytest  # noqa: F401
    from dc.ps4.dump_valida import classificar
    r = classificar({'eboot.bin': b'\x7fE', 'sce_sys/param.sfo': b'\x00PSF'}, {'eboot.bin': 2, 'sce_sys/param.sfo': 5})
    assert (r['estado'], r['eboot']) == ('incompleto', 'desconhecido')
    with pytest.raises(TypeError):
        classificar([], {})
