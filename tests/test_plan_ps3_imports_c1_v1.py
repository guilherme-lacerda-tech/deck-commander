import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    from dc.ps3.cobertura_hle import cobertura
    IMP = [{'biblioteca': 'cellGcmSys', 'nid': 0x15bae46b, 'chamadas': 10}, {'biblioteca': 'cellGcmSys', 'nid': 0x15bae46b, 'chamadas': 5},
           {'biblioteca': 'cellGcmSys', 'nid': 1, 'chamadas': 3}, {'biblioteca': 'sysPrxForUser', 'nid': 2, 'chamadas': 7}, {'biblioteca': 'cellSpurs', 'nid': 3, 'chamadas': 7}]
    r = cobertura(IMP, {'cellGcmSys': [0x15bae46b]})
    assert (r['total'], r['cobertas'], r['percentual']) == (4, 1, 25.0)
