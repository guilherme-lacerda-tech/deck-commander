import struct as s
import pytest
from dc import ps3_pkg_cab_v3 as m
def pkg(p,ct=4):
    b=bytearray(256)
    b[:4]=b'\x7fPKG' # magic
    s.pack_into('>HH',b,4,0x8000,1) # revision, tipo
    s.pack_into('>III',b,8,128,1,144) # metadata offset, count, header_size ABSOLUTO
    s.pack_into('>I',b,20,28) # item_count
    s.pack_into('>QQQ',b,24,256,192,64) # total_size, data_offset, data_size
    b[48:84]=b'UP9000-BCUS98232_00-GOWABDPATCH00001' # CID 36
    s.pack_into('>II',b,128,2,4) # TLV id=2, comprimento do valor=4
    s.pack_into('>I',b,136,ct) # valor, BE32
    p.write_bytes(b); return p

def test_cab(tmp_path):
    p=pkg(tmp_path/'p');assert m.cabecalho(p)==dict(revision=32768,pkg_type=1,metadata_offset=128,metadata_count=1,header_size=144,item_count=28,total_size=256,data_offset=192,data_size=64,content_id='UP9000-BCUS98232_00-GOWABDPATCH00001')
    p.write_bytes(p.read_bytes()[:-1])
    with pytest.raises(ValueError):m.cabecalho(p)
