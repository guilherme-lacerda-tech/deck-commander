import pytest
from dc import malha_glb_export as m
import struct,json
from dc import gltf_resumo
def test_glb(tmp_path):
 x=m.exportar(dict(vertices=[(0,0,0),(1,0,0),(0,1,0)],faces=[(0,1,2)]));assert struct.unpack_from('<4sII',x)==(b'glTF',2,len(x));n=struct.unpack_from('<I',x,12)[0];j=json.loads(x[20:20+n]);assert j['accessors'][0]['max']==[1,1,0] and j['accessors'][1]['count']==3;assert struct.unpack_from('<3I',x,28+n+36)==(0,1,2);p=tmp_path/'a.glb';p.write_bytes(x);assert gltf_resumo.resumir(p)['malhas']==1
def test_bad():
 with pytest.raises(ValueError):m.exportar(dict(vertices=[(0,0,0)],faces=[]))
def test_index():
 with pytest.raises(ValueError):m.exportar(dict(vertices=[(0,0,0),(1,0,0),(0,1,0)],faces=[(0,1,3)]))
