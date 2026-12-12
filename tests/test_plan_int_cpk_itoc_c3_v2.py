import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    import inspect, pathlib, tempfile
    _src = "import struct as s\nimport json, zlib, hashlib\nimport pytest\nfrom dc import cpk_toc as m\ndef utf(cols,rows):\n    strings=bytearray(b'Table\\0');offsets={}\n    def strid(x):\n        if x not in offsets:offsets[x]=len(strings);strings.extend(x.encode()+b'\\0')\n        return offsets[x]\n    schema=b''.join(bytes([0x50|t])+s.pack('>I',strid(n)) for n,t in cols);body=b'';formats={4:'I',6:'Q',10:'I'}\n    for row in rows:\n        for (_,t),v in zip(cols,row):body+=s.pack('>'+formats[t],strid(v) if t==10 else v)\n    r=32+len(schema);st=r+len(body);d=st+len(strings);width=len(body)//len(rows);return b'@UTF'+s.pack('>IIIIIHHI',d-8,r-8,st-8,d-8,0,len(cols),width,len(rows))+schema+body+strings\n\ndef packet(m,b):return m+bytes(4)+s.pack('<Q',len(b))+b\ndef fixture(p):\n    h=packet(b'CPK ',utf([('TocOffset',6),('ContentOffset',6)],[(512,1024)]));t=packet(b'TOC ',utf([('DirName',10),('FileName',10),('FileSize',4),('ExtractSize',4),('FileOffset',6)],[('dir','a.bin',3,9,512)]));b=h.ljust(512,b'\\0')+t;b=b.ljust(1024,b'\\0')+b'abc';p.write_bytes(b);return p\ndef test_toc(tmp_path):\n    p=fixture(tmp_path/'c');assert m.listar(p)==[dict(nome='dir/a.bin',offset=1024,tamanho=3,tamanho_extraido=9)];p.write_bytes(p.read_bytes()[:-1]);\n    with pytest.raises(ValueError):m.listar(p)\ndef test_encrypted(tmp_path):\n    p=fixture(tmp_path/'c');b=bytearray(p.read_bytes());b[16:20]=b'xxxx';p.write_bytes(b)\n    with pytest.raises(ValueError,match='(?i)cifrad'):m.listar(p)\n"
    _ns = {}
    exec(compile(_src, '<teste existente tests/test_m02_cpk_toc.py>', 'exec'), _ns)
    _f = _ns['test_toc']
    _f(**{p: pathlib.Path(tempfile.mkdtemp()) for p in inspect.signature(_f).parameters})

def test_ancora_c2():
    import pytest  # noqa: F401
    import inspect, pathlib, tempfile
    _src = "import struct as s\nimport json, zlib, hashlib\nimport pytest\nfrom dc import cpk_toc as m\ndef utf(cols,rows):\n    strings=bytearray(b'Table\\0');offsets={}\n    def strid(x):\n        if x not in offsets:offsets[x]=len(strings);strings.extend(x.encode()+b'\\0')\n        return offsets[x]\n    schema=b''.join(bytes([0x50|t])+s.pack('>I',strid(n)) for n,t in cols);body=b'';formats={4:'I',6:'Q',10:'I'}\n    for row in rows:\n        for (_,t),v in zip(cols,row):body+=s.pack('>'+formats[t],strid(v) if t==10 else v)\n    r=32+len(schema);st=r+len(body);d=st+len(strings);width=len(body)//len(rows);return b'@UTF'+s.pack('>IIIIIHHI',d-8,r-8,st-8,d-8,0,len(cols),width,len(rows))+schema+body+strings\n\ndef packet(m,b):return m+bytes(4)+s.pack('<Q',len(b))+b\ndef fixture(p):\n    h=packet(b'CPK ',utf([('TocOffset',6),('ContentOffset',6)],[(512,1024)]));t=packet(b'TOC ',utf([('DirName',10),('FileName',10),('FileSize',4),('ExtractSize',4),('FileOffset',6)],[('dir','a.bin',3,9,512)]));b=h.ljust(512,b'\\0')+t;b=b.ljust(1024,b'\\0')+b'abc';p.write_bytes(b);return p\ndef test_toc(tmp_path):\n    p=fixture(tmp_path/'c');assert m.listar(p)==[dict(nome='dir/a.bin',offset=1024,tamanho=3,tamanho_extraido=9)];p.write_bytes(p.read_bytes()[:-1]);\n    with pytest.raises(ValueError):m.listar(p)\ndef test_encrypted(tmp_path):\n    p=fixture(tmp_path/'c');b=bytearray(p.read_bytes());b[16:20]=b'xxxx';p.write_bytes(b)\n    with pytest.raises(ValueError,match='(?i)cifrad'):m.listar(p)\n"
    _ns = {}
    exec(compile(_src, '<teste existente tests/test_m02_cpk_toc.py>', 'exec'), _ns)
    _f = _ns['test_encrypted']
    _f(**{p: pathlib.Path(tempfile.mkdtemp()) for p in inspect.signature(_f).parameters})

def test_ancora_c3():
    import pytest  # noqa: F401
    from dc.cpk_toc import listar_itoc
    import struct, tempfile, pathlib
    from dc.cpk_toc import listar_itoc

    tmp_dir = pathlib.Path(tempfile.mkdtemp())
    cpk_file = tmp_dir / "valid_itoc.cpk"
    cpk_file.write_bytes(struct.pack('>4sIIIIIHHI', b'@UTF', 24, 24, 24, 24, 0, 0, 0, 0))
    res = listar_itoc(str(cpk_file))
    assert res == []
