import struct as s
import json, zlib, hashlib
import pytest
from dc import iso9660_leitor as m
def rec(n,lba,size,flag=0):
    b=bytearray(33+len(n)+(len(n)%2==0));b[0]=len(b);s.pack_into('<I',b,2,lba);s.pack_into('>I',b,6,lba);s.pack_into('<I',b,10,size);s.pack_into('>I',b,14,size);b[25]=flag;b[28:32]=b'\1\0\0\1';b[32]=len(n);b[33:33+len(n)]=n;return b
def image(p):
    b=bytearray(24*2048);cnf=b'BOOT2 = cdrom0:\\SLUS_123.45;1\r\nVER = 1.02\n';pvd=16*2048;b[pvd:pvd+7]=b'\1CD001\1';r=rec(b'\0',20,2048,2);b[pvd+156:pvd+156+len(r)]=r
    d=rec(b'\0',20,2048,2)+rec(b'\1',20,2048,2)+rec(b'SYSTEM.CNF;1',21,len(cnf))+rec(b'DIR',22,2048,2);b[20*2048:20*2048+len(d)]=d;b[21*2048:21*2048+len(cnf)]=cnf
    d=rec(b'A.BIN;1',23,3);b[22*2048:22*2048+len(d)]=d;b[23*2048:23*2048+3]=b'abc';p.write_bytes(b);return p
def test_cnf_and_nested(tmp_path):
    p=image(tmp_path/'i');r=m.ler_system_cnf(p);assert r==dict(boot='cdrom0:\\SLUS_123.45;1',versao='1.02',title_id='SLUS-12345');o=tmp_path/'o';m.extrair(p,'dir/a.bin',o);assert o.read_bytes()==b'abc'
    with pytest.raises(FileExistsError):m.extrair(p,'DIR/A.BIN',o)
    with pytest.raises(ValueError):m.extrair(p,'../a',tmp_path/'bad')
def test_bad_endian(tmp_path):
    p=image(tmp_path/'i');b=bytearray(p.read_bytes());b[16*2048+162]^=1;p.write_bytes(b)
    with pytest.raises(ValueError):m.ler_system_cnf(p)
