import struct as s
import pytest
from dc import ps3_pkg_v3 as m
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

def test_pkg(tmp_path):
    p=pkg(tmp_path/'p');r=m.listar(p)
    assert r==dict(content_id='UP9000-BCUS98232_00-GOWABDPATCH00001',pkg_type=1,revision=32768,item_count=28,total_size=256,data_offset=192,data_size=64,content_type=4,categoria='dados_ou_patch',cifrada=True,itens=None)
    assert m.listar(pkg(p,5))['categoria']=='jogo'
    assert m.listar(pkg(p,99))['categoria']=='desconhecida'
def test_bad_metadata(tmp_path):
    p=pkg(tmp_path/'p');b=bytearray(p.read_bytes());s.pack_into('>I',b,132,256);p.write_bytes(b)
    with pytest.raises(ValueError):m.listar(p)
def test_truncado(tmp_path):
    p=pkg(tmp_path/'p');p.write_bytes(p.read_bytes()[:-1])
    with pytest.raises(ValueError):m.listar(p)
