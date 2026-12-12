import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    from dc.ktx2_niveis import resumir
    import inspect, pathlib, tempfile
    _src = "import struct as s\nimport json, zlib, hashlib\nimport pytest\nfrom dc import ktx2_niveis as m\ndef test_ktx(tmp_path):\n    b=bytes.fromhex('AB4B5458203230BB0D0A1A0A')+s.pack('<9I',37,1,8,4,0,0,1,2,0)+s.pack('<4I2Q',128,4,0,0,0,0)+s.pack('<6Q',144,128,128,136,8,8)+bytes(144);p=tmp_path/'k';p.write_bytes(b);r=m.resumir(p);assert r==dict(largura=8,altura=4,profundidade=0,faces=1,camadas=0,vk_format=37,supercompressao=0,niveis=[dict(offset=144,tamanho=128,descomprimido=128),dict(offset=136,tamanho=8,descomprimido=8)]);p.write_bytes(b[:-1]);\n    with pytest.raises(ValueError):m.resumir(p)\ndef test_bad_metadata(tmp_path):\n    b=bytes.fromhex('AB4B5458203230BB0D0A1A0A')+s.pack('<9I',37,1,8,4,0,0,1,1,0)+s.pack('<4I2Q',4,20,0,0,0,0)+s.pack('<3Q',104,4,4)+bytes(4);p=tmp_path/'k';p.write_bytes(b)\n    with pytest.raises(ValueError):m.resumir(p)\n"
    _ns = {}
    exec(compile(_src, '<oraculo importado test_m02_ktx2_niveis.py>', 'exec'), _ns)
    _f = _ns['test_ktx']
    _f(**{p: pathlib.Path(tempfile.mkdtemp()) for p in inspect.signature(_f).parameters})

def test_ancora_c2():
    import pytest  # noqa: F401
    from dc.ktx2_niveis import resumir
    import inspect, pathlib, tempfile
    _src = "import struct as s\nimport json, zlib, hashlib\nimport pytest\nfrom dc import ktx2_niveis as m\ndef test_ktx(tmp_path):\n    b=bytes.fromhex('AB4B5458203230BB0D0A1A0A')+s.pack('<9I',37,1,8,4,0,0,1,2,0)+s.pack('<4I2Q',128,4,0,0,0,0)+s.pack('<6Q',144,128,128,136,8,8)+bytes(144);p=tmp_path/'k';p.write_bytes(b);r=m.resumir(p);assert r==dict(largura=8,altura=4,profundidade=0,faces=1,camadas=0,vk_format=37,supercompressao=0,niveis=[dict(offset=144,tamanho=128,descomprimido=128),dict(offset=136,tamanho=8,descomprimido=8)]);p.write_bytes(b[:-1]);\n    with pytest.raises(ValueError):m.resumir(p)\ndef test_bad_metadata(tmp_path):\n    b=bytes.fromhex('AB4B5458203230BB0D0A1A0A')+s.pack('<9I',37,1,8,4,0,0,1,1,0)+s.pack('<4I2Q',4,20,0,0,0,0)+s.pack('<3Q',104,4,4)+bytes(4);p=tmp_path/'k';p.write_bytes(b)\n    with pytest.raises(ValueError):m.resumir(p)\n"
    _ns = {}
    exec(compile(_src, '<oraculo importado test_m02_ktx2_niveis.py>', 'exec'), _ns)
    _f = _ns['test_bad_metadata']
    _f(**{p: pathlib.Path(tempfile.mkdtemp()) for p in inspect.signature(_f).parameters})
