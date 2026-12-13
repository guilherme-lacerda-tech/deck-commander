import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    from dc.unityfs_blocos import resumir
    import inspect, pathlib, tempfile
    _src = "import struct as s\nimport json, zlib, hashlib\nimport pytest\nfrom dc import unityfs_blocos as m\ndef fixture(p,v=6,end=False,compressed=False,bad=False):\n    info=bytes(16)+s.pack('>II I H I QQI',1,10,4,2,1,2,20 if bad else 6,0)+b'a\\0';payload=b'ABCD';stored=b'xyz' if compressed else info;flags=64|(128 if end else 0)|(2 if compressed else 0);prefix=b'UnityFS\\0'+s.pack('>I',v)+b'5.x.x\\0'+b'2019.4\\0';hsize=len(prefix)+20;pad=(-hsize%16) if v==7 else 0;h=prefix+s.pack('>QIII',hsize+pad+len(stored)+len(payload),len(stored),len(info),flags)+bytes(pad);p.write_bytes(h+(payload+stored if end else stored+payload));return p\n@pytest.mark.parametrize('v,end',[(6,False),(7,True)])\ndef test_plain(tmp_path,v,end):\n    p=fixture(tmp_path/'u',v,end);r=m.resumir(p);assert r['suportado'] and r['versao']==v;assert r['blocos']==[dict(tamanho=10,comprimido=4,compressao=2)];assert r['arquivos']==[dict(nome='a',offset=2,tamanho=6)]\ndef test_compressed_and_bad(tmp_path):\n    p=fixture(tmp_path/'u',compressed=True);r=m.resumir(p);assert not r['suportado'] and r['compressao']==2 and r['blocos'] is None\n    with pytest.raises(ValueError):m.resumir(fixture(p,bad=True))\n"
    _ns = {}
    exec(compile(_src, '<oraculo importado test_m02_unityfs_blocos.py>', 'exec'), _ns)
    _f = _ns['test_compressed_and_bad']
    _f(**{p: pathlib.Path(tempfile.mkdtemp()) for p in inspect.signature(_f).parameters})
