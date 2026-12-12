import struct as s
import json, zlib, hashlib
import pytest
from dc import stfs_tabela as m
def image(p,magic=b'LIVE',flags=1):
    base=0x4000+(1 if flags else 2)*4096;b=bytearray(base+4096);b[:4]=magic;s.pack_into('>I',b,0x340,0x4000);b[0x379]=0x24;b[0x37b]=flags;s.pack_into('<H',b,0x37c,1)
    def rec(n,d,k,p,block):
        r=bytearray(64);r[:len(n)]=n;r[40]=len(n)|(128 if d else 0);r[47:50]=block.to_bytes(3,'little');s.pack_into('>HI',r,50,p,k);return r
    b[base:base+64]=rec(b'dir',True,0,65535,0);b[base+128:base+192]=rec(b'a',False,99,0,4);p.write_bytes(b);return p,base
def test_layouts(tmp_path):
    for magic,flags in [(b'LIVE',1),(b'CON ',0),(b'PIRS',1)]:
        p,_=image(tmp_path/'x',magic,flags);assert m.listar(p)==[dict(nome='dir',diretorio=True,tamanho=0,bloco=0),dict(nome='dir/a',diretorio=False,tamanho=99,bloco=4)]
def test_invalid_parent(tmp_path):
    p,o=image(tmp_path/'x');b=bytearray(p.read_bytes());s.pack_into('>H',b,o+50,0);p.write_bytes(b)
    with pytest.raises(ValueError):m.listar(p)
def test_unsupported(tmp_path):
    p,o=image(tmp_path/'x');b=bytearray(p.read_bytes());s.pack_into('<H',b,0x37c,2);p.write_bytes(b)
    with pytest.raises(ValueError):m.listar(p)
