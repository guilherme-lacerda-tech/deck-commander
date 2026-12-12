import struct as s
import pytest
from dc import stfs_multibloco as m
B=4096
def fixture(p):
    b=bytearray(10*B);b[:4]=b'LIVE';s.pack_into('>I',b,0x340,4*B);b[0x379]=0x24;b[0x37b]=1;s.pack_into('<H',b,0x37c,2);b[0x37e:0x381]=(2).to_bytes(3,'little');b[4*B+2*24+21:4*B+2*24+24]=(4).to_bytes(3,'big');b[4*B+4*24+21:4*B+4*24+24]=b'\xff'*3
    def rec(o,name,flags,parent,size,start):
        b[o:o+len(name)]=name;b[o+40]=flags|len(name);b[o+47:o+50]=start.to_bytes(3,'little');s.pack_into('>HI',b,o+50,parent,size)
    rec(7*B+64,b'd',128,65535,0,0);rec(9*B+128,b'f',0,1,10,8);p.write_bytes(b);return p
def test_chain(tmp_path):
    p=fixture(tmp_path/'x');assert m.listar(p)==[dict(nome='d',diretorio=True,tamanho=0,bloco=0),dict(nome='d/f',diretorio=False,tamanho=10,bloco=8)]
def test_cycle(tmp_path):
    p=fixture(tmp_path/'x');b=bytearray(p.read_bytes());b[4*B+2*24+21:4*B+2*24+24]=(2).to_bytes(3,'big');p.write_bytes(b)
    with pytest.raises(ValueError):m.listar(p)
def test_truncado(tmp_path):
    p=fixture(tmp_path/'x');p.write_bytes(p.read_bytes()[:-1]);
    with pytest.raises(ValueError):m.listar(p)
