import struct as s
import pytest
from dc import stfs_cab_v3 as m
def imagem(p, magic=b'LIVE', flags=1, first=0):
    aligned = 0x4000
    base = aligned + (first + (1 if flags else 2))*4096
    b = bytearray(base+4096)
    b[:4] = magic                          # assinatura de quatro bytes
    s.pack_into('>I',b,0x340,aligned)       # header size, BE
    b[0x379] = 0x24                       # descritor em offset FIXO
    b[0x37b] = flags                      # bit 0: uma cópia hash
    s.pack_into('<H',b,0x37c,1)            # um bloco de tabela
    b[0x37e:0x381] = first.to_bytes(3,'little') # primeiro bloco lógico
    p.write_bytes(b)
    return p,base

def test_offsets(tmp_path):
    for magic,flags,first in [(b'LIVE',1,0),(b'CON ',0,0),(b'PIRS',1,3)]:
        p,o=imagem(tmp_path/'x',magic,flags,first)
        assert m.cabecalho(p)=={'offset_tabela':o}
def test_invalidos(tmp_path):
    p,o=imagem(tmp_path/'x'); original=p.read_bytes()
    for offset,value in [(0,b'BAD!'),(0x379,b'\x00'),(0x37b,b'\x02'),(0x37c,b'\x02\x00'),(0x37e,b'\xaa\x00\x00')]:
        b=bytearray(original); b[offset:offset+len(value)]=value; p.write_bytes(b)
        with pytest.raises(ValueError): m.cabecalho(p)
    p.write_bytes(original[:-1])
    with pytest.raises(ValueError): m.cabecalho(p)
