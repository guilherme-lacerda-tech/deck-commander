import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    from dc.cpk_itoc import listar
    import inspect, pathlib, tempfile
    _src = "import struct as s\nimport pytest\nfrom dc import cpk_itoc as m\ndef utf(cols,rows):\n    strings=bytearray();names={}\n    for k,t in cols:names[k]=len(strings);strings+=k.encode()+b'\\0'\n    schema=b''.join(bytes([0x50|t])+s.pack('>I',names[k]) for k,t in cols);data=bytearray();rdata=bytearray()\n    for row in rows:\n        for (k,t),v in zip(cols,row):\n            if t==11:rdata+=s.pack('>II',len(data),len(v));data+=v\n            else:rdata+=s.pack('>'+{2:'H',4:'I',6:'Q'}[t],v)\n    ro=32+len(schema);so=ro+len(rdata);do=so+len(strings);end=do+len(data);w=len(rdata)//len(rows) if rows else 0\n    return s.pack('>4sIIIIIHHI',b'@UTF',end-8,ro-8,so-8,do-8,0,len(cols),w,len(rows))+schema+rdata+strings+data\ndef pkt(m,b):return m+bytes(4)+s.pack('<Q',len(b))+b\ndef fixture(p,dup=False):\n    h=utf([('ItocOffset',6),('ContentOffset',6),('Align',2),('Files',4)],[(512,1024,16,2)])\n    lo=utf([('ID',2),('FileSize',2),('ExtractSize',2)],[(5,7,11)]);hi=utf([('ID',2),('FileSize',4),('ExtractSize',4)],[(5 if dup else 2,17,20)]);i=utf([('DataL',11),('DataH',11)],[(lo,hi)]);b=bytearray(1088);h=pkt(b'CPK ',h);i=pkt(b'ITOC',i);b[:len(h)]=h;b[512:512+len(i)]=i;p.write_bytes(b);return p\ndef test_itoc(tmp_path):\n    p=fixture(tmp_path/'x');assert m.listar(p)==[dict(nome='0002',offset=1024,tamanho=17,tamanho_extraido=20),dict(nome='0005',offset=1056,tamanho=7,tamanho_extraido=11)]\ndef test_duplicate(tmp_path):\n    with pytest.raises(ValueError):m.listar(fixture(tmp_path/'x',True))\ndef test_truncated(tmp_path):\n    p=fixture(tmp_path/'x');p.write_bytes(p.read_bytes()[:1057]);\n    with pytest.raises(ValueError):m.listar(p)\n"
    _ns = {}
    exec(compile(_src, '<oraculo importado test_m03_cpk_itoc.py>', 'exec'), _ns)
    _f = _ns['test_itoc']
    _f(**{p: pathlib.Path(tempfile.mkdtemp()) for p in inspect.signature(_f).parameters})

def test_ancora_c2():
    import pytest  # noqa: F401
    from dc.cpk_itoc import listar
    import inspect, pathlib, tempfile
    _src = "import struct as s\nimport pytest\nfrom dc import cpk_itoc as m\ndef utf(cols,rows):\n    strings=bytearray();names={}\n    for k,t in cols:names[k]=len(strings);strings+=k.encode()+b'\\0'\n    schema=b''.join(bytes([0x50|t])+s.pack('>I',names[k]) for k,t in cols);data=bytearray();rdata=bytearray()\n    for row in rows:\n        for (k,t),v in zip(cols,row):\n            if t==11:rdata+=s.pack('>II',len(data),len(v));data+=v\n            else:rdata+=s.pack('>'+{2:'H',4:'I',6:'Q'}[t],v)\n    ro=32+len(schema);so=ro+len(rdata);do=so+len(strings);end=do+len(data);w=len(rdata)//len(rows) if rows else 0\n    return s.pack('>4sIIIIIHHI',b'@UTF',end-8,ro-8,so-8,do-8,0,len(cols),w,len(rows))+schema+rdata+strings+data\ndef pkt(m,b):return m+bytes(4)+s.pack('<Q',len(b))+b\ndef fixture(p,dup=False):\n    h=utf([('ItocOffset',6),('ContentOffset',6),('Align',2),('Files',4)],[(512,1024,16,2)])\n    lo=utf([('ID',2),('FileSize',2),('ExtractSize',2)],[(5,7,11)]);hi=utf([('ID',2),('FileSize',4),('ExtractSize',4)],[(5 if dup else 2,17,20)]);i=utf([('DataL',11),('DataH',11)],[(lo,hi)]);b=bytearray(1088);h=pkt(b'CPK ',h);i=pkt(b'ITOC',i);b[:len(h)]=h;b[512:512+len(i)]=i;p.write_bytes(b);return p\ndef test_itoc(tmp_path):\n    p=fixture(tmp_path/'x');assert m.listar(p)==[dict(nome='0002',offset=1024,tamanho=17,tamanho_extraido=20),dict(nome='0005',offset=1056,tamanho=7,tamanho_extraido=11)]\ndef test_duplicate(tmp_path):\n    with pytest.raises(ValueError):m.listar(fixture(tmp_path/'x',True))\ndef test_truncated(tmp_path):\n    p=fixture(tmp_path/'x');p.write_bytes(p.read_bytes()[:1057]);\n    with pytest.raises(ValueError):m.listar(p)\n"
    _ns = {}
    exec(compile(_src, '<oraculo importado test_m03_cpk_itoc.py>', 'exec'), _ns)
    _f = _ns['test_duplicate']
    _f(**{p: pathlib.Path(tempfile.mkdtemp()) for p in inspect.signature(_f).parameters})

def test_ancora_c3():
    import pytest  # noqa: F401
    from dc.cpk_itoc import listar
    import inspect, pathlib, tempfile
    _src = "import struct as s\nimport pytest\nfrom dc import cpk_itoc as m\ndef utf(cols,rows):\n    strings=bytearray();names={}\n    for k,t in cols:names[k]=len(strings);strings+=k.encode()+b'\\0'\n    schema=b''.join(bytes([0x50|t])+s.pack('>I',names[k]) for k,t in cols);data=bytearray();rdata=bytearray()\n    for row in rows:\n        for (k,t),v in zip(cols,row):\n            if t==11:rdata+=s.pack('>II',len(data),len(v));data+=v\n            else:rdata+=s.pack('>'+{2:'H',4:'I',6:'Q'}[t],v)\n    ro=32+len(schema);so=ro+len(rdata);do=so+len(strings);end=do+len(data);w=len(rdata)//len(rows) if rows else 0\n    return s.pack('>4sIIIIIHHI',b'@UTF',end-8,ro-8,so-8,do-8,0,len(cols),w,len(rows))+schema+rdata+strings+data\ndef pkt(m,b):return m+bytes(4)+s.pack('<Q',len(b))+b\ndef fixture(p,dup=False):\n    h=utf([('ItocOffset',6),('ContentOffset',6),('Align',2),('Files',4)],[(512,1024,16,2)])\n    lo=utf([('ID',2),('FileSize',2),('ExtractSize',2)],[(5,7,11)]);hi=utf([('ID',2),('FileSize',4),('ExtractSize',4)],[(5 if dup else 2,17,20)]);i=utf([('DataL',11),('DataH',11)],[(lo,hi)]);b=bytearray(1088);h=pkt(b'CPK ',h);i=pkt(b'ITOC',i);b[:len(h)]=h;b[512:512+len(i)]=i;p.write_bytes(b);return p\ndef test_itoc(tmp_path):\n    p=fixture(tmp_path/'x');assert m.listar(p)==[dict(nome='0002',offset=1024,tamanho=17,tamanho_extraido=20),dict(nome='0005',offset=1056,tamanho=7,tamanho_extraido=11)]\ndef test_duplicate(tmp_path):\n    with pytest.raises(ValueError):m.listar(fixture(tmp_path/'x',True))\ndef test_truncated(tmp_path):\n    p=fixture(tmp_path/'x');p.write_bytes(p.read_bytes()[:1057]);\n    with pytest.raises(ValueError):m.listar(p)\n"
    _ns = {}
    exec(compile(_src, '<oraculo importado test_m03_cpk_itoc.py>', 'exec'), _ns)
    _f = _ns['test_truncated']
    _f(**{p: pathlib.Path(tempfile.mkdtemp()) for p in inspect.signature(_f).parameters})
