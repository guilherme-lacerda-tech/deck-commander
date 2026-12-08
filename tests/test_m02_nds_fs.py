import struct as s
import json, zlib, hashlib
import pytest
from dc import nds_fs as m
def fixture(p):
    root=b'\x01a\x81d'+s.pack('<H',0xf001)+b'\0';sub=b'\x01b\0';fnt=s.pack('<IHHIHH',16,0,2,16+len(root),1,0xf000)+root+sub;b=bytearray(0x500);s.pack_into('<4I',b,0x40,0x200,len(fnt),0x300,16);b[0x200:0x200+len(fnt)]=fnt;s.pack_into('<4I',b,0x300,0x400,0x403,0x410,0x412);b[0x400:0x403]=b'abc';b[0x410:0x412]=b'xy';p.write_bytes(b);return p
def test_fs(tmp_path):
    p=fixture(tmp_path/'n');assert [e['nome'] for e in m.listar(p)]==['a','d/b'];m.extrair(p,'d/b',tmp_path/'o');assert (tmp_path/'o').read_bytes()==b'xy'
def test_bad(tmp_path):
    p=fixture(tmp_path/'n');b=bytearray(p.read_bytes());s.pack_into('<I',b,0x30c,0x900);p.write_bytes(b)
    with pytest.raises(ValueError):m.listar(p)
