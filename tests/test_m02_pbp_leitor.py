import struct as s
import json, zlib, hashlib
import pytest
from dc import pbp_leitor as m
def fixture(p):
    p.write_bytes(s.pack('<4s9I',b'\0PBP',0x10000,40,43,45,45,45,46,46,48)+b'abc12ZXXYY');return p
def test_sections(tmp_path):
    p=fixture(tmp_path/'p');a=m.listar(p);assert len(a)==8;assert a[0]==dict(nome='PARAM.SFO',offset=40,tamanho=3,cifrada=False);assert a[2]['tamanho']==0 and a[6]['cifrada'] and a[7]['cifrada'];o=tmp_path/'o';m.extrair(p,'ICON0.PNG',o);assert o.read_bytes()==b'12'
    with pytest.raises(ValueError):m.extrair(p,'DATA.PSP',tmp_path/'no')
    with pytest.raises(FileExistsError):m.extrair(p,'ICON0.PNG',o)
def test_bad(tmp_path):
    p=fixture(tmp_path/'p');b=bytearray(p.read_bytes());s.pack_into('<I',b,12,39);p.write_bytes(b)
    with pytest.raises(ValueError):m.listar(p)
