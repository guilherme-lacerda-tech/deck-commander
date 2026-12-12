import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    from dc.malha_lod import reduzir
    import inspect, pathlib, tempfile
    _src = "import pytest\nfrom dc import malha_lod as m\ndef quad():return dict(vertices=[(0,0,0),(1,0,0),(1,1,0),(0,1,0)],faces=[(0,1,2),(0,2,3)])\ndef test_colapso():\n r=m.reduzir(quad(),1,.5);assert r['atingiu'] and len(r['faces'])==1 and len(r['vertices'])==3 and r['erro']==.5;assert (.5,0,0) in r['vertices']\ndef test_limite():\n r=m.reduzir(quad(),1,.49);assert not r['atingiu'] and len(r['faces'])==2 and r['erro']==0\ndef test_bad():\n with pytest.raises(ValueError):m.reduzir(quad(),0,1)\n"
    _ns = {}
    exec(compile(_src, '<oraculo importado test_m04_malha_lod.py>', 'exec'), _ns)
    _f = _ns['test_colapso']
    _f(**{p: pathlib.Path(tempfile.mkdtemp()) for p in inspect.signature(_f).parameters})
