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
    from dc.gltf_resumo import reduzir_malha_deck
    vertices = []
    for y in range(5):
        for x in range(5):
            vertices.append([x * 0.1, y * 0.1, 0.0])
    faces = []
    for y in range(4):
        for x in range(4):
            a = y * 5 + x
            b = a + 1
            c = a + 5
            d = c + 1
            faces.append([a, b, c])
            faces.append([b, d, c])
    mesh = {'vertices': vertices, 'faces': faces}
    result = reduzir_malha_deck(mesh, 8, 1.0)
    assert 0 < len(result['faces']) <= 8
    assert len(result['faces']) < len(faces)
    for v in result['vertices']:
        assert len(v) == 3
    for f in result['faces']:
        assert len(f) == 3 and len(set(f)) == 3
        assert all(0 <= i < len(result['vertices']) for i in f)

def test_ancora_c7():
    import pytest  # noqa: F401
    from dc.gltf_resumo import reduzir_malha_deck
    mesh = {'vertices': [[0.0, 0.0, 0.0], [0.1, 0.0, 0.0], [0.0, 0.1, 0.0], [0.0, 0.0, 0.1]], 'faces': [[0, 1, 2], [0, 1, 3]]}
    result = reduzir_malha_deck(mesh, 10, 1.0)
    assert len(result['faces']) == 2
    try:
        reduzir_malha_deck(mesh, 0, 1.0)
    except ValueError:
        pass
    else:
        raise AssertionError('alvo_faces=0 deveria levantar ValueError')
