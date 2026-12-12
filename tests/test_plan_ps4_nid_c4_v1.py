import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    from dc.ps4.nid import nid
    assert nid('clock_gettime') == 'lLMT9vJAck0'
    assert nid('msync') == 'tZY4+SZNFhA'
    assert nid('__progname') == 'djxxOmW6-aw'
    assert nid('__pthread_cxa_finalize') == 'kbw4UHHSYy0'

def test_ancora_c2():
    import pytest  # noqa: F401
    from dc.ps4.nid import nid
    with pytest.raises(ValueError):
        nid('')
    with pytest.raises(ValueError):
        nid(None)

def test_ancora_c3():
    import pytest  # noqa: F401
    from dc.ps4.nid import nid
    from dc.ps4.nid import decodificar
    assert decodificar('lLMT9vJAck0#A#B') == {'nid': 'lLMT9vJAck0', 'biblioteca': 0, 'modulo': 1}
    assert decodificar('lLMT9vJAck0#BA#-')['biblioteca'] == 64 and decodificar('lLMT9vJAck0#BA#-')['modulo'] == 63
    for ruim in ('lLMT9vJAck0', 'curto#A#A', 'lLMT9vJAck0#A', 'lLMT9vJAck0#A#*'):
        with pytest.raises(ValueError):
            decodificar(ruim)

def test_ancora_c4():
    import pytest  # noqa: F401
    from dc.ps4.nid import nid
    from dc.ps4.nid import resolver
    r = resolver(['lLMT9vJAck0#A#A', 'AAAAAAAAAAA#A#A'], ['clock_gettime', 'msync'])
    assert r == {'lLMT9vJAck0#A#A': 'clock_gettime', 'AAAAAAAAAAA#A#A': None}
