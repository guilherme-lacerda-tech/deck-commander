import pytest
from dc import ps3_self_segmentos as m
import struct
def test_segmentos(tmp_path):
 p=tmp_path/'x.self';e=bytearray(64);e[:7]=bytes([127])+b'ELF'+bytes([2,2,1]);struct.pack_into('>HH',e,54,56,1)
 p.write_bytes(struct.pack('>4sIHHIQQ',b'SCE'+bytes(1),2,0,1,0,208,10)+struct.pack('>10Q',3,0,112,0,0,176,0,0,0,0)+e+struct.pack('>QQIIQ',208,10,2,0,1)+bytes(10))
 assert m.listar(p,208)==[dict(offset=208,tamanho=10,compressao=2,flag_cifragem=1)]
 with pytest.raises(ValueError):m.listar(p,207)
