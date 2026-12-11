def test_caso_1():
    from dc.ps4.dump_valida import classificar
    r = classificar({'eboot.bin': b'\x7fELF\x02\x01', 'sce_sys/param.sfo': b'\x00PSF'}, {'eboot.bin': 10, 'sce_sys/param.sfo': 5})
    assert (r['estado'], r['eboot'], r['faltando']) == ('decifrado', 'elf', [])

def test_caso_2():
    r = classificar({'eboot.bin': b'\x4f\x15\x3d\x1d', 'sce_sys/param.sfo': b'\x00PSF'}, {'eboot.bin': 4, 'sce_sys/param.sfo': 5})
    assert (r['estado'], r['eboot'], r['faltando']) == ('decifrado', 'self', [])

def test_caso_3():
    r = classificar({'eboot.bin': b'\x00\x01\x02\x03', 'sce_sys/param.sfo': b'\x00PSF'}, {'eboot.bin': 4, 'sce_sys/param.sfo': 5})
    assert (r['estado'], r['eboot'], r['faltando']) == ('cifrado', 'desconhecido', [])

def test_caso_4():
    r = classificar({'eboot.bin': b'\x7fELF\x02\x01'}, {'eboot.bin': 10})
    assert (r['estado'], r['eboot'], r['faltando']) == ('incompleto', 'desconhecido', ['sce_sys/param.sfo'])

def test_caso_5():
    r = classificar({'sce_sys/param.sfo': b'\x00PSF'}, {'sce_sys/param.sfo': 5})
    assert (r['estado'], r['eboot'], r['faltando']) == ('incompleto', 'ausente', ['eboot.bin'])


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    from dc.ps4.dump_valida import classificar
    r = classificar({'eboot.bin': b'\x7fELF\x02\x01', 'sce_sys/param.sfo': b'\x00PSF'}, {'eboot.bin': 10, 'sce_sys/param.sfo': 5})
    assert (r['estado'], r['eboot'], r['faltando']) == ('decifrado', 'elf', [])
