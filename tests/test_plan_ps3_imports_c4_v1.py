import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    from dc.ps3.cobertura_hle import cobertura
    IMP = [{'biblioteca': 'cellGcmSys', 'nid': 0x15bae46b, 'chamadas': 10}, {'biblioteca': 'cellGcmSys', 'nid': 0x15bae46b, 'chamadas': 5},
           {'biblioteca': 'cellGcmSys', 'nid': 1, 'chamadas': 3}, {'biblioteca': 'sysPrxForUser', 'nid': 2, 'chamadas': 7}, {'biblioteca': 'cellSpurs', 'nid': 3, 'chamadas': 7}]
    r = cobertura(IMP, {'cellGcmSys': [0x15bae46b]})
    assert (r['total'], r['cobertas'], r['percentual']) == (4, 1, 25.0)

def test_ancora_c2():
    import pytest  # noqa: F401
    from dc.ps3.cobertura_hle import cobertura
    IMP = [{'biblioteca': 'cellGcmSys', 'nid': 1, 'chamadas': 3}, {'biblioteca': 'sysPrxForUser', 'nid': 2, 'chamadas': 7}, {'biblioteca': 'cellSpurs', 'nid': 3, 'chamadas': 7}, {'biblioteca': 'cellSpurs', 'nid': 3, 'chamadas': 1}]
    r = cobertura(IMP, {})
    assert [tuple(x) for x in r['faltando']] == [('cellSpurs', '0x00000003', 8), ('sysPrxForUser', '0x00000002', 7), ('cellGcmSys', '0x00000001', 3)]

def test_ancora_c3():
    import pytest  # noqa: F401
    from dc.ps3.cobertura_hle import cobertura
    IMP = [{'biblioteca': 'cellGcmSys', 'nid': 9, 'chamadas': 1}, {'biblioteca': 'cellGcmSys', 'nid': 1, 'chamadas': 3}, {'biblioteca': 'cellSpurs', 'nid': 3, 'chamadas': 7}]
    r = cobertura(IMP, {'cellGcmSys': {9}})
    assert r['por_biblioteca']['cellGcmSys'] == {'total': 2, 'cobertas': 1}
    assert r['por_biblioteca']['cellSpurs'] == {'total': 1, 'cobertas': 0}

def test_ancora_c4():
    import pytest  # noqa: F401
    from dc.ps3.cobertura_hle import cobertura
    for nid in (-1, 2 ** 32):
        with pytest.raises(ValueError):
            cobertura([{'biblioteca': 'a', 'nid': nid, 'chamadas': 1}], {})
    assert cobertura([], {})['percentual'] == 0.0
