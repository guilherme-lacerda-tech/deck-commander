import pytest
from dc import r5900_simbolos as m
import struct
from dc import elf_segmentos
def fixture(p):
 h=bytearray(256); struct.pack_into('<I',h,32,52); struct.pack_into('<HH',h,46,40,4)
 struct.pack_into('<10I',h,92,0,3,0,0,212,5,0,0,1,0);h[212:217]=b'\0foo\0'
 struct.pack_into('<10I',h,132,0,2,0,0,220,16,1,0,4,16);struct.pack_into('<IIIBBH',h,220,1,4096,4,18,0,1)
 struct.pack_into('<10I',h,172,0,9,0,0,236,8,2,0,4,8);struct.pack_into('<II',h,236,4096,4);p.write_bytes(h)
def test_sym(tmp_path,monkeypatch):
 monkeypatch.setattr(elf_segmentos,'resumir',lambda p:dict(bits=32,endian='little',machine=8));p=tmp_path/'a';fixture(p);r=m.tabela(p);assert r['simbolos']==[dict(nome='foo',valor=4096,tamanho=4,info=18,secao=1)];assert r['relocacoes']==[dict(offset=4096,tipo=4,simbolo='foo',addend=None)]
def test_truncado(tmp_path,monkeypatch):
 monkeypatch.setattr(elf_segmentos,'resumir',lambda p:dict(bits=32,endian='little',machine=8));p=tmp_path/'a';p.write_bytes(b'X'*20)
 with pytest.raises(ValueError):m.tabela(p)
def test_outro(tmp_path,monkeypatch):
 monkeypatch.setattr(elf_segmentos,'resumir',lambda p:dict(bits=64,endian='little',machine=62))
 with pytest.raises(ValueError):m.tabela(tmp_path/'a')
