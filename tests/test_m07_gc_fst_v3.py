import struct as s
import pytest
from dc import gc_fst_v3 as m
def gc(p):
    b=bytearray(0x1000)
    s.pack_into('>I',b,0x1c,0xc2339f3d) # magic GC em +28, NÃO zero
    root=s.pack('>III',0x1000000,0,3)   # dir raiz, 3 registros total
    directory=s.pack('>III',0x1000000,0,3) # nome offset 0, pai 0, fim 3 exclusivo
    file=s.pack('>III',4,0x900,3)      # nome offset 4, offset absoluto, tamanho
    fst=root+directory+file+b'dir\0x\0' # tabela strings começa após 3*12
    s.pack_into('>II',b,0x424,0x500,len(fst)) # posição e tamanho FST em bytes
    b[0x500:0x500+len(fst)]=fst
    b[0x900:0x903]=b'abc'
    p.write_bytes(b); return p

def test_gc(tmp_path):
    p=gc(tmp_path/'g'); assert m.listar_gc(p)==[dict(nome='dir/x',offset=0x900,tamanho=3)]
    b=bytearray(p.read_bytes());s.pack_into('>I',b,0x500+12+4,2);p.write_bytes(b)
    with pytest.raises(ValueError):m.listar_gc(p)
def test_limites(tmp_path):
    p=gc(tmp_path/'g');b=bytearray(p.read_bytes());s.pack_into('>I',b,0x500+24+4,0x1000);p.write_bytes(b)
    with pytest.raises(ValueError):m.listar_gc(p)
