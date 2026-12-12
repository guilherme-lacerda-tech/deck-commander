import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    from dc.ps3_self_segmentos import listar
    import inspect, pathlib, tempfile
    _src = "import pytest\nfrom dc import ps3_self_segmentos as m\nimport struct\ndef test_segmentos(tmp_path):\n p=tmp_path/'x.self';e=bytearray(64);e[:7]=bytes([127])+b'ELF'+bytes([2,2,1]);struct.pack_into('>HH',e,54,56,1)\n p.write_bytes(struct.pack('>4sIHHIQQ',b'SCE'+bytes(1),2,0,1,0,208,10)+struct.pack('>10Q',3,0,112,0,0,176,0,0,0,0)+e+struct.pack('>QQIIQ',208,10,2,0,1)+bytes(10))\n assert m.listar(p,208)==[dict(offset=208,tamanho=10,compressao=2,flag_cifragem=1)]\n with pytest.raises(ValueError):m.listar(p,207)\n"
    _ns = {}
    exec(compile(_src, '<oraculo importado test_m05_ps3_self_segmentos.py>', 'exec'), _ns)
    _f = _ns['test_segmentos']
    _f(**{p: pathlib.Path(tempfile.mkdtemp()) for p in inspect.signature(_f).parameters})
