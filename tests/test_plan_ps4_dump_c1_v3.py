import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    from dc.ps4.dump_valida import classificar
    r = classificar({'eboot.bin': b'\x7fELF\x02\x01', 'sce_sys/param.sfo': b'\x00PSF'}, {'eboot.bin': 10, 'sce_sys/param.sfo': 5})
    assert (r['estado'], r['eboot'], r['faltando']) == ('decifrado', 'elf', [])
