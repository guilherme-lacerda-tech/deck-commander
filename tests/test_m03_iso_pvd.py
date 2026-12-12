import struct as s
import pytest
from dc import iso_pvd as m
def fixture(p,ps3=False):
    b=bytearray(20*2048);o=16*2048;b[o:o+7]=b'\1CD001\1';b[o+40:o+72]=(b'PS3VOLUME' if ps3 else b'GENERIC').ljust(32,b' ');s.pack_into('<I',b,o+80,20);s.pack_into('>I',b,o+84,20);s.pack_into('<H',b,o+128,2048);s.pack_into('>H',b,o+130,2048)
    if ps3:s.pack_into('>IIII',b,0,1,0,0,19)
    p.write_bytes(b);return p
def test_pvd(tmp_path):
    p=fixture(tmp_path/'x');assert m.resumir(p)==dict(volume='GENERIC',blocos=20,bloco_bytes=2048,bytes_declarados=40960,ps3_candidato=False);assert m.resumir(fixture(p,True))['ps3_candidato']
def test_bad(tmp_path):
    p=fixture(tmp_path/'x',True);b=bytearray(p.read_bytes());s.pack_into('>I',b,12,8);p.write_bytes(b)
    with pytest.raises(ValueError,match='cifrada'):m.resumir(p)
    p=fixture(p);b=bytearray(p.read_bytes());b[16*2048+87]^=1;p.write_bytes(b)
    with pytest.raises(ValueError):m.resumir(p)
