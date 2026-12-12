import struct as s
import pytest
from dc import nds_fs_v3 as m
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

def test_fs(tmp_path):
    p=fixture(tmp_path/'n');assert m.listar(p)==[dict(nome='a',offset=0x400,tamanho=3),dict(nome='d/b',offset=0x410,tamanho=2)]
    o=tmp_path/'o';m.extrair(p,'d/b',o);assert o.read_bytes()==b'xy'
    with pytest.raises(FileExistsError):m.extrair(p,'d/b',o)
def test_bad(tmp_path):
    p=fixture(tmp_path/'n');b=bytearray(p.read_bytes());s.pack_into('<I',b,0x30c,0x900);p.write_bytes(b)
    with pytest.raises(ValueError):m.listar(p)
