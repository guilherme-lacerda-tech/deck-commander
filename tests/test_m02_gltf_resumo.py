import struct as s
import json, zlib, hashlib
import pytest
from dc import gltf_resumo as m
def test_json(tmp_path):
    p=tmp_path/'g';p.write_text(json.dumps(dict(asset=dict(version='2.0'),meshes=[{}],materials=[{},{}],textures=[],buffers=[dict(byteLength=20,uri='https://invalid.example/x')])));assert m.resumir(p)==dict(formato='gltf',malhas=1,materiais=2,texturas=0,buffers=[20],bytes_buffers=20)
def glb(p,n=5):
    b=json.dumps(dict(asset=dict(version='2.0'),buffers=[dict(byteLength=n)])).encode();b+=b' '*(-len(b)%4);chunks=s.pack('<I4s',len(b),b'JSON')+b+s.pack('<I4s',8,b'BIN\0')+bytes(8);p.write_bytes(s.pack('<4sII',b'glTF',2,12+len(chunks))+chunks);return p
def test_bin(tmp_path):
    p=glb(tmp_path/'g');assert m.resumir(p)['buffers']==[5];assert m.resumir(p)['formato']=='glb'
    with pytest.raises(ValueError):m.resumir(glb(p,9))
    p=glb(p);p.write_bytes(p.read_bytes()[:-1]);
    with pytest.raises(ValueError):m.resumir(p)
