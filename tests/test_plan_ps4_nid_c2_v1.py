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
