import struct as s
import json, zlib, hashlib
import pytest
from dc import ktx2_niveis as m
def test_ktx(tmp_path):
    b=bytes.fromhex('AB4B5458203230BB0D0A1A0A')+s.pack('<9I',37,1,8,4,0,0,1,2,0)+s.pack('<4I2Q',128,4,0,0,0,0)+s.pack('<6Q',144,128,128,136,8,8)+bytes(144);p=tmp_path/'k';p.write_bytes(b);r=m.resumir(p);assert r==dict(largura=8,altura=4,profundidade=0,faces=1,camadas=0,vk_format=37,supercompressao=0,niveis=[dict(offset=144,tamanho=128,descomprimido=128),dict(offset=136,tamanho=8,descomprimido=8)]);p.write_bytes(b[:-1]);
    with pytest.raises(ValueError):m.resumir(p)
def test_bad_metadata(tmp_path):
    b=bytes.fromhex('AB4B5458203230BB0D0A1A0A')+s.pack('<9I',37,1,8,4,0,0,1,1,0)+s.pack('<4I2Q',4,20,0,0,0,0)+s.pack('<3Q',104,4,4)+bytes(4);p=tmp_path/'k';p.write_bytes(b)
    with pytest.raises(ValueError):m.resumir(p)
