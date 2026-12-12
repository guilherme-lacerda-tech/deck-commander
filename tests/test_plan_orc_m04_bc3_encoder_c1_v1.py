import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    from dc.bc3_encoder import bloco
    import inspect, pathlib, tempfile
    _src = "import pytest\nfrom dc import bc3_encoder as m\ndef test_alpha():\n b=m.bloco(bytes([255,0,0,255]*8+[255,0,0,0]*8));assert b[:2]==bytes([255,0]);assert int.from_bytes(b[2:8],'little')==sum(1<<(3*i) for i in range(8,16));assert len(b)==16\ndef test_constante():\n b=m.bloco(bytes([0,0,0,120])*16);assert b[:8]==bytes([120,120])+bytes(6)\ndef test_imagem():\n assert len(m.imagem(bytes([1,2,3,0])*9,3,3))==16\n with pytest.raises(ValueError):m.imagem(b'',1,1)\n"
    _ns = {}
    exec(compile(_src, '<oraculo importado test_m04_bc3_encoder.py>', 'exec'), _ns)
    _f = _ns['test_alpha']
    _f(**{p: pathlib.Path(tempfile.mkdtemp()) for p in inspect.signature(_f).parameters})
