import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    from dc.malha_loop import subdividir
    import inspect, pathlib, tempfile
    _src = "import pytest\nfrom dc import malha_loop as m\ndef test_boundary():\n r=m.subdividir(dict(vertices=[(0,0,0),(2,0,0),(0,2,0)],faces=[(0,1,2)]));assert len(r['vertices'])==6 and len(r['faces'])==4;assert r['vertices'][0]==(.25,.25,0) and r['vertices'][3]==(1,0,0);assert r['faces']==[(0,3,4),(1,5,3),(2,4,5),(3,5,4)]\ndef test_interior():\n r=m.subdividir(dict(vertices=[(0,0,0),(2,0,0),(0,2,0),(0,0,2)],faces=[(0,2,1),(0,1,3),(1,2,3),(2,0,3)]));assert len(r['vertices'])==10 and len(r['faces'])==16 and r['vertices'][4]==(.75,.25,.25)\ndef test_bad():\n with pytest.raises(ValueError):m.subdividir(dict(vertices=[(0,0,0)],faces=[]))\n"
    _ns = {}
    exec(compile(_src, '<oraculo importado test_m04_malha_loop.py>', 'exec'), _ns)
    _f = _ns['test_boundary']
    _f(**{p: pathlib.Path(tempfile.mkdtemp()) for p in inspect.signature(_f).parameters})
