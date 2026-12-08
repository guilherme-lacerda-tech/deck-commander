import struct as s
import pytest
from dc import ps3_pkg_meta_v3 as m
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

def test_meta(tmp_path):
    p=pkg(tmp_path/'p');cab=dict(metadata_offset=128,metadata_count=1,header_size=144,data_offset=192,total_size=256)
    assert m.tipo_conteudo(p,cab)==4
    p=pkg(p,5);assert m.tipo_conteudo(p,cab)==5
    b=bytearray(p.read_bytes());s.pack_into('>I',b,132,256);p.write_bytes(b)
    with pytest.raises(ValueError):m.tipo_conteudo(p,cab)
    assert m.tipo_conteudo(p,dict(cab,metadata_count=0)) is None
