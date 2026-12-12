import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    from dc.psarc_lzma import listar
    import inspect, pathlib, tempfile
    _src = "import struct as s,lzma\nimport pytest\nfrom dc import psarc_lzma as m\ndef fixture(p,bad=False):\n    names=b'a.bin\\n';raw=b'X'*256;comp=lzma.compress(raw,format=lzma.FORMAT_ALONE);comp=comp[:-1] if bad else comp;end=32+60+2;pos=end\n    r=lambda i,x,o:bytes(16)+s.pack('>I',i)+x.to_bytes(5,'big')+o.to_bytes(5,'big')\n    p.write_bytes(s.pack('>4sI4sIIIII',b'PSAR',0x10004,b'lzma',end,30,2,256,0)+r(0,len(names),pos)+r(1,len(raw),pos+len(names))+bytes([len(names),len(comp)])+names+comp);return p\ndef test_lzma(tmp_path):\n    p=fixture(tmp_path/'x');o=tmp_path/'o';before=p.read_bytes();assert m.listar(p)[0]['suportado'];m.extrair(p,'a.bin',o);assert o.read_bytes()==b'X'*256 and p.read_bytes()==before\n    with pytest.raises(FileExistsError):m.extrair(p,'a.bin',o)\ndef test_bad(tmp_path):\n    p=fixture(tmp_path/'x',True);o=tmp_path/'o'\n    with pytest.raises(ValueError):m.extrair(p,'a.bin',o)\n    assert not o.exists()\n"
    _ns = {}
    exec(compile(_src, '<oraculo importado test_m03_psarc_lzma.py>', 'exec'), _ns)
    _f = _ns['test_lzma']
    _f(**{p: pathlib.Path(tempfile.mkdtemp()) for p in inspect.signature(_f).parameters})
