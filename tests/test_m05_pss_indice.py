import pytest
from dc import pss_indice as m
def test_pss(tmp_path):
 p=tmp_path/'a.pss';pack=bytes([0,0,1,0xba,0x44])+bytes(9);pes=bytes([0,0,1,0xe0,0,5,0x80,0,0,1,2]);end=bytes([0,0,1,0xb9]);p.write_bytes(pack+pes+end)
 assert m.indexar(p)==[dict(id=0xba,offset=4,tamanho=10),dict(id=0xe0,offset=20,tamanho=5),dict(id=0xb9,offset=29,tamanho=0)]
 p.write_bytes(pack+pes[:-1]);
 with pytest.raises(ValueError):m.indexar(p)
