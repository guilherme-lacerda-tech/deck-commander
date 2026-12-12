import pytest
from dc import ps3_sce_info as m
import struct
def test_sce(tmp_path):
 p=tmp_path/'x.self';p.write_bytes(struct.pack('>4sIHHIQQ',b'SCE'+bytes(1),2,0,1,32,64,10)+bytes(42))
 assert m.ler(p)==dict(versao=2,flags=0,tipo=1,metadata_offset=32,header_len=64,data_len=10,estado='payload_nao_analisado')
 p.write_bytes(p.read_bytes()[:50]);
 with pytest.raises(ValueError):m.ler(p)
