import struct as s
import pytest
from dc import wii_part_v3 as m
def wii(p):
    b=bytearray(0x50000)
    s.pack_into('>I',b,0x18,0x5d1c9ea3)    # magic Wii +24
    s.pack_into('>II',b,0x40000,1,0x40020//4) # grupo 0 count 1, offset em palavras
    # grupos 1..3 vazios
    s.pack_into('>II',b,0x40020,0x48000//4,0) # partição, tipo 0
    p.write_bytes(b);return p

def test_wii(tmp_path):
    p=wii(tmp_path/'w');assert m.listar_wii(p)==[dict(offset=0x48000,tipo=0,cifrada=True)]
    b=bytearray(p.read_bytes());s.pack_into('>I',b,0x40020,0x50000//4);p.write_bytes(b)
    with pytest.raises(ValueError):m.listar_wii(p)
