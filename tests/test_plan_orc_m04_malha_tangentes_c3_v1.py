import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    from dc.malha_tangentes import tangentes
    import inspect, pathlib, tempfile
    _src = 'import pytest\nfrom dc import malha_tangentes as m\ndef tri():return dict(vertices=[(0,0,0),(1,0,0),(0,1,0)],faces=[(0,1,2)])\ndef test_t():assert m.tangentes(tri(),[(0,0),(1,0),(0,1)])==[(1,0,0,1)]*3\ndef test_mirror():assert m.tangentes(tri(),[(0,0),(1,0),(0,-1)])==[(1,0,0,-1)]*3\ndef test_degen():\n assert m.tangentes(tri(),[(0,0)]*3)==[(0,0,0,1)]*3\n with pytest.raises(ValueError):m.tangentes(tri(),[])\n'
    _ns = {}
    exec(compile(_src, '<oraculo importado test_m04_malha_tangentes.py>', 'exec'), _ns)
    _f = _ns['test_t']
    _f(**{p: pathlib.Path(tempfile.mkdtemp()) for p in inspect.signature(_f).parameters})

def test_ancora_c2():
    import pytest  # noqa: F401
    from dc.malha_tangentes import tangentes
    import inspect, pathlib, tempfile
    _src = 'import pytest\nfrom dc import malha_tangentes as m\ndef tri():return dict(vertices=[(0,0,0),(1,0,0),(0,1,0)],faces=[(0,1,2)])\ndef test_t():assert m.tangentes(tri(),[(0,0),(1,0),(0,1)])==[(1,0,0,1)]*3\ndef test_mirror():assert m.tangentes(tri(),[(0,0),(1,0),(0,-1)])==[(1,0,0,-1)]*3\ndef test_degen():\n assert m.tangentes(tri(),[(0,0)]*3)==[(0,0,0,1)]*3\n with pytest.raises(ValueError):m.tangentes(tri(),[])\n'
    _ns = {}
    exec(compile(_src, '<oraculo importado test_m04_malha_tangentes.py>', 'exec'), _ns)
    _f = _ns['test_mirror']
    _f(**{p: pathlib.Path(tempfile.mkdtemp()) for p in inspect.signature(_f).parameters})

def test_ancora_c3():
    import pytest  # noqa: F401
    from dc.malha_tangentes import tangentes
    import inspect, pathlib, tempfile
    _src = 'import pytest\nfrom dc import malha_tangentes as m\ndef tri():return dict(vertices=[(0,0,0),(1,0,0),(0,1,0)],faces=[(0,1,2)])\ndef test_t():assert m.tangentes(tri(),[(0,0),(1,0),(0,1)])==[(1,0,0,1)]*3\ndef test_mirror():assert m.tangentes(tri(),[(0,0),(1,0),(0,-1)])==[(1,0,0,-1)]*3\ndef test_degen():\n assert m.tangentes(tri(),[(0,0)]*3)==[(0,0,0,1)]*3\n with pytest.raises(ValueError):m.tangentes(tri(),[])\n'
    _ns = {}
    exec(compile(_src, '<oraculo importado test_m04_malha_tangentes.py>', 'exec'), _ns)
    _f = _ns['test_degen']
    _f(**{p: pathlib.Path(tempfile.mkdtemp()) for p in inspect.signature(_f).parameters})
