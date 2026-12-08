import struct as s
import json, zlib, hashlib
import pytest
from dc import xiso_leitor as m
def image(p):
    b=bytearray(40*2048);o=32*2048;magic=b'MICROSOFT*XBOX*MEDIA';b[o:o+20]=magic;b[o+2028:o+2048]=magic;s.pack_into('<II',b,o+20,33,64)
    def rec(sec,k,a,n,l=0,r=0):return s.pack('<HHIIBB',l,r,sec,k,a,len(n))+n
    r=rec(35,3,0,b'b.bin',8);b[33*2048:33*2048+len(r)]=r;r=rec(34,32,16,b'a');b[33*2048+32:33*2048+32+len(r)]=r;r=rec(36,2,0,b'c');b[34*2048:34*2048+len(r)]=r;b[35*2048:35*2048+3]=b'abc';b[36*2048:36*2048+2]=b'xy';p.write_bytes(b);return p
def test_tree(tmp_path):
    p=image(tmp_path/'i');assert [e['nome'] for e in m.listar(p)]==['a/c','b.bin'];o=tmp_path/'o';m.extrair(p,'a/c',o);assert o.read_bytes()==b'xy'
def test_cycle(tmp_path):
    p=image(tmp_path/'i');b=bytearray(p.read_bytes());s.pack_into('<H',b,33*2048+32,8);p.write_bytes(b)
    with pytest.raises(ValueError):m.listar(p)
