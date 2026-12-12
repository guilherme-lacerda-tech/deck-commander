import pytest
from dc import iso_raiz_v2 as m
import struct
def rec(n,lba,size,flag=0):
    b=bytearray(33+len(n)+(len(n)%2==0)); b[0]=len(b)
    struct.pack_into('<I',b,2,lba); struct.pack_into('>I',b,6,lba)
    struct.pack_into('<I',b,10,size); struct.pack_into('>I',b,14,size)
    b[25]=flag; b[32]=len(n); b[33:33+len(n)]=n; return b
def test_root(tmp_path):
    b=bytearray(24*2048); at=16*2048; b[at:at+7]=b'\1CD001\1'; r=rec(b'\0',20,2048,2); b[at+156:at+156+len(r)]=r
    p=tmp_path/'i';p.write_bytes(b); assert m.pvd(p)==dict(nome='\x00',lba=20,tamanho=2048,diretorio=True)
    b[at+162]^=1;p.write_bytes(b)
    with pytest.raises(ValueError):m.pvd(p)
def test_record():
    assert m.registro(rec(b'A.BIN;1',2,3),10000)==dict(nome='A.BIN',lba=2,tamanho=3,diretorio=False)
    with pytest.raises(ValueError):m.registro(rec(b'A',200,3),10000)
