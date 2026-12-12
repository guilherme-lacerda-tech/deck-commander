import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    import inspect, pathlib, tempfile
    _src = "import struct as s\nimport json, zlib, hashlib\nimport pytest\nfrom dc import gltf_resumo as m\ndef test_json(tmp_path):\n    p=tmp_path/'g';p.write_text(json.dumps(dict(asset=dict(version='2.0'),meshes=[{}],materials=[{},{}],textures=[],buffers=[dict(byteLength=20,uri='https://invalid.example/x')])));assert m.resumir(p)==dict(formato='gltf',malhas=1,materiais=2,texturas=0,buffers=[20],bytes_buffers=20)\ndef glb(p,n=5):\n    b=json.dumps(dict(asset=dict(version='2.0'),buffers=[dict(byteLength=n)])).encode();b+=b' '*(-len(b)%4);chunks=s.pack('<I4s',len(b),b'JSON')+b+s.pack('<I4s',8,b'BIN\\0')+bytes(8);p.write_bytes(s.pack('<4sII',b'glTF',2,12+len(chunks))+chunks);return p\ndef test_bin(tmp_path):\n    p=glb(tmp_path/'g');assert m.resumir(p)['buffers']==[5];assert m.resumir(p)['formato']=='glb'\n    with pytest.raises(ValueError):m.resumir(glb(p,9))\n    p=glb(p);p.write_bytes(p.read_bytes()[:-1]);\n    with pytest.raises(ValueError):m.resumir(p)\n"
    _ns = {}
    exec(compile(_src, '<teste existente tests/test_m02_gltf_resumo.py>', 'exec'), _ns)
    _f = _ns['test_json']
    _f(**{p: pathlib.Path(tempfile.mkdtemp()) for p in inspect.signature(_f).parameters})

def test_ancora_c2():
    import pytest  # noqa: F401
    import inspect, pathlib, tempfile
    _src = "import struct as s\nimport json, zlib, hashlib\nimport pytest\nfrom dc import gltf_resumo as m\ndef test_json(tmp_path):\n    p=tmp_path/'g';p.write_text(json.dumps(dict(asset=dict(version='2.0'),meshes=[{}],materials=[{},{}],textures=[],buffers=[dict(byteLength=20,uri='https://invalid.example/x')])));assert m.resumir(p)==dict(formato='gltf',malhas=1,materiais=2,texturas=0,buffers=[20],bytes_buffers=20)\ndef glb(p,n=5):\n    b=json.dumps(dict(asset=dict(version='2.0'),buffers=[dict(byteLength=n)])).encode();b+=b' '*(-len(b)%4);chunks=s.pack('<I4s',len(b),b'JSON')+b+s.pack('<I4s',8,b'BIN\\0')+bytes(8);p.write_bytes(s.pack('<4sII',b'glTF',2,12+len(chunks))+chunks);return p\ndef test_bin(tmp_path):\n    p=glb(tmp_path/'g');assert m.resumir(p)['buffers']==[5];assert m.resumir(p)['formato']=='glb'\n    with pytest.raises(ValueError):m.resumir(glb(p,9))\n    p=glb(p);p.write_bytes(p.read_bytes()[:-1]);\n    with pytest.raises(ValueError):m.resumir(p)\n"
    _ns = {}
    exec(compile(_src, '<teste existente tests/test_m02_gltf_resumo.py>', 'exec'), _ns)
    _f = _ns['test_bin']
    _f(**{p: pathlib.Path(tempfile.mkdtemp()) for p in inspect.signature(_f).parameters})

def test_ancora_c3():
    import pytest  # noqa: F401
    import inspect, pathlib, tempfile
    _src = "import pytest\nfrom dc import malha_glb_export as m\nimport struct,json\nfrom dc import gltf_resumo\ndef test_glb(tmp_path):\n x=m.exportar(dict(vertices=[(0,0,0),(1,0,0),(0,1,0)],faces=[(0,1,2)]));assert struct.unpack_from('<4sII',x)==(b'glTF',2,len(x));n=struct.unpack_from('<I',x,12)[0];j=json.loads(x[20:20+n]);assert j['accessors'][0]['max']==[1,1,0] and j['accessors'][1]['count']==3;assert struct.unpack_from('<3I',x,28+n+36)==(0,1,2);p=tmp_path/'a.glb';p.write_bytes(x);assert gltf_resumo.resumir(p)['malhas']==1\ndef test_bad():\n with pytest.raises(ValueError):m.exportar(dict(vertices=[(0,0,0)],faces=[]))\ndef test_index():\n with pytest.raises(ValueError):m.exportar(dict(vertices=[(0,0,0),(1,0,0),(0,1,0)],faces=[(0,1,3)]))\n"
    _ns = {}
    exec(compile(_src, '<teste existente tests/test_m04_malha_glb_export.py>', 'exec'), _ns)
    _f = _ns['test_glb']
    _f(**{p: pathlib.Path(tempfile.mkdtemp()) for p in inspect.signature(_f).parameters})

def test_ancora_c4():
    import pytest  # noqa: F401
    import inspect, pathlib, tempfile
    _src = "import pytest\nfrom dc import malha_glb_export as m\nimport struct,json\nfrom dc import gltf_resumo\ndef test_glb(tmp_path):\n x=m.exportar(dict(vertices=[(0,0,0),(1,0,0),(0,1,0)],faces=[(0,1,2)]));assert struct.unpack_from('<4sII',x)==(b'glTF',2,len(x));n=struct.unpack_from('<I',x,12)[0];j=json.loads(x[20:20+n]);assert j['accessors'][0]['max']==[1,1,0] and j['accessors'][1]['count']==3;assert struct.unpack_from('<3I',x,28+n+36)==(0,1,2);p=tmp_path/'a.glb';p.write_bytes(x);assert gltf_resumo.resumir(p)['malhas']==1\ndef test_bad():\n with pytest.raises(ValueError):m.exportar(dict(vertices=[(0,0,0)],faces=[]))\ndef test_index():\n with pytest.raises(ValueError):m.exportar(dict(vertices=[(0,0,0),(1,0,0),(0,1,0)],faces=[(0,1,3)]))\n"
    _ns = {}
    exec(compile(_src, '<teste existente tests/test_m04_malha_glb_export.py>', 'exec'), _ns)
    _f = _ns['test_bad']
    _f(**{p: pathlib.Path(tempfile.mkdtemp()) for p in inspect.signature(_f).parameters})

def test_ancora_c5():
    import pytest  # noqa: F401
    import inspect, pathlib, tempfile
    _src = "import pytest\nfrom dc import malha_glb_export as m\nimport struct,json\nfrom dc import gltf_resumo\ndef test_glb(tmp_path):\n x=m.exportar(dict(vertices=[(0,0,0),(1,0,0),(0,1,0)],faces=[(0,1,2)]));assert struct.unpack_from('<4sII',x)==(b'glTF',2,len(x));n=struct.unpack_from('<I',x,12)[0];j=json.loads(x[20:20+n]);assert j['accessors'][0]['max']==[1,1,0] and j['accessors'][1]['count']==3;assert struct.unpack_from('<3I',x,28+n+36)==(0,1,2);p=tmp_path/'a.glb';p.write_bytes(x);assert gltf_resumo.resumir(p)['malhas']==1\ndef test_bad():\n with pytest.raises(ValueError):m.exportar(dict(vertices=[(0,0,0)],faces=[]))\ndef test_index():\n with pytest.raises(ValueError):m.exportar(dict(vertices=[(0,0,0),(1,0,0),(0,1,0)],faces=[(0,1,3)]))\n"
    _ns = {}
    exec(compile(_src, '<teste existente tests/test_m04_malha_glb_export.py>', 'exec'), _ns)
    _f = _ns['test_index']
    _f(**{p: pathlib.Path(tempfile.mkdtemp()) for p in inspect.signature(_f).parameters})

def test_ancora_c6():
    import pytest  # noqa: F401
    from dc.gltf_resumo import malha_subdividida
    mesh = {'vertices': [(0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)], 'faces': [(0, 1, 2), (0, 1, 3), (0, 2, 3), (1, 2, 3)]}
    out = malha_subdividida(mesh)
    assert len(out['vertices']) == 10
    assert len(out['faces']) == 16
    assert all(len(f) == 3 and all(0 <= i < len(out['vertices']) for i in f) for f in out['faces'])
    assert all(len(v) == 3 for v in out['vertices'])
    assert all(-0.001 <= c <= 1.001 for v in out['vertices'] for c in v)
    assert mesh['vertices'][0] == (0.0, 0.0, 0.0) and len(mesh['vertices']) == 4 and len(mesh['faces']) == 4

def test_ancora_c7():
    import pytest  # noqa: F401
    from dc.gltf_resumo import malha_subdividida
    mesh = {'vertices': [(0.0, 0.0, 0.0), (2.0, 0.0, 0.0), (0.0, 2.0, 0.0)], 'faces': [(0, 1, 2)]}
    out = malha_subdividida(mesh)
    assert len(out['vertices']) == 6
    assert len(out['faces']) == 4
    verts = [tuple(round(float(c), 6) for c in v) for v in out['vertices']]
    assert (1.0, 0.0, 0.0) in verts
    assert (1.0, 1.0, 0.0) in verts
    assert (0.0, 1.0, 0.0) in verts

def test_ancora_c8():
    import pytest  # noqa: F401
    from dc.gltf_resumo import malha_subdividida
    mesh = {'vertices': [(0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)], 'faces': [(0, 1, 2), (0, 1, 3), (0, 2, 3), (1, 2, 3)]}
    out2 = malha_subdividida(mesh, niveis=2)
    assert len(out2['vertices']) == 34
    assert len(out2['faces']) == 64
    try:
        malha_subdividida({'vertices': [(0.0, 0.0, 0.0), (1.0, 0.0, 0.0)], 'faces': [(0, 1, 2)]})
        raise AssertionError('esperava ValueError para malha invalida')
    except ValueError:
        pass
    try:
        malha_subdividida({'vertices': [(0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)], 'faces': [(0, 1, 99)]})
        raise AssertionError('esperava ValueError para indice invalido')
    except ValueError:
        pass
