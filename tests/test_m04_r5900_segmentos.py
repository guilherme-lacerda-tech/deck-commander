import pytest
from dc import r5900_segmentos as m
import struct
from dc import elf_segmentos
def test_elf(tmp_path):
 p=tmp_path/'test.elf'; h=bytearray(128); h[:7]=b'\x7fELF\x01\x01\x01'; struct.pack_into('<HHIIIIIHHHHHH',h,16,2,8,1,0x1000,52,0,0,52,32,1,0,0,0); struct.pack_into('<8I',h,52,1,124,0x1000,0,4,4,5,4); h[124:]=b'abcd'; p.write_bytes(h)
 assert m.segmentos(p)==[{'base':4096,'dados':b'abcd'}]
def test_sem_exec(tmp_path,monkeypatch):
 p=tmp_path/'x'; p.write_bytes(b'abcd'); monkeypatch.setattr(elf_segmentos,'resumir',lambda p:dict(bits=32,endian='little',machine=8,segmentos=[dict(flags=4,vaddr=0,filesz=4,offset=0)])); assert m.segmentos(p)==[]
def test_arquitetura(tmp_path,monkeypatch):
 monkeypatch.setattr(elf_segmentos,'resumir',lambda p:dict(bits=64,endian='little',machine=62,segmentos=[]))
 with pytest.raises(ValueError): m.segmentos(tmp_path/'x')
