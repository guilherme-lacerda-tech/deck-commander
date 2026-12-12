import struct as s
import json, zlib, hashlib
import pytest
from dc import gc_wii_disco as m
def test_gc(tmp_path):
    b=bytearray(0x1000);s.pack_into('>I',b,0x1c,0xc2339f3d);fst=s.pack('>9I',0x1000000,0,3,0x1000000,0,3,4,0x900,3)+b'dir\0x\0';s.pack_into('>II',b,0x424,0x500,len(fst));b[0x500:0x500+len(fst)]=fst;b[0x900:0x903]=b'abc';p=tmp_path/'g';p.write_bytes(b);assert m.listar(p)==[dict(nome='dir/x',offset=0x900,tamanho=3)];m.extrair(p,'dir/x',tmp_path/'o');assert (tmp_path/'o').read_bytes()==b'abc'
    b[0x500+12+4:0x500+12+8]=b'\0\0\0\2';p.write_bytes(b)
    with pytest.raises(ValueError):m.listar(p)
def test_wii(tmp_path):
    b=bytearray(0x50000);s.pack_into('>I',b,0x18,0x5d1c9ea3);s.pack_into('>II',b,0x40000,1,0x40020//4);s.pack_into('>II',b,0x40020,0x48000//4,0);p=tmp_path/'w';p.write_bytes(b);assert m.listar(p)==[dict(offset=0x48000,tipo=0,cifrada=True)]
    with pytest.raises(ValueError):m.extrair(p,'x',tmp_path/'o')
