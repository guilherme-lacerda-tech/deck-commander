import struct as s
import pytest
from dc import nds_nomes_v3 as m
def fixture(p):
    root=b'\x01a\x81d'+s.pack('<H',0xf001)+b'\0' # arquivo a, dir d, terminador
    sub=b'\x01b\0' # arquivo b, terminador
    fnt=s.pack('<IHH',16,0,2)+s.pack('<IHH',16+len(root),1,0xf000)+root+sub
    b=bytearray(0x500)
    s.pack_into('<II',b,0x40,0x200,len(fnt)) # FNT offset/tamanho
    s.pack_into('<II',b,0x48,0x300,16) # FAT offset/tamanho
    b[0x200:0x200+len(fnt)]=fnt
    s.pack_into('<II',b,0x300,0x400,0x403) # FAT ID 0
    s.pack_into('<II',b,0x308,0x410,0x412) # FAT ID 1
    b[0x400:0x403]=b'abc'; b[0x410:0x412]=b'xy'
    p.write_bytes(b);return p

def test_nomes(tmp_path):
    p=fixture(tmp_path/'n'); b=p.read_bytes()[0x200:0x21a]
    assert m.nomes(b,2)==[dict(nome='a',id=0),dict(nome='d/b',id=1)]
    for offset,value in [(14,1),(22,1)]:
        bad=bytearray(b); bad[offset]=value
        with pytest.raises(ValueError):m.nomes(bad,2)
    with pytest.raises(ValueError):m.nomes(b,1)
    with pytest.raises(ValueError):m.nomes(b[:-1],2)
