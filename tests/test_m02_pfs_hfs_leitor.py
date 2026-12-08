import struct as s
import json, zlib, hashlib
import pytest
from dc import pfs_hfs_leitor as m
def image(p,magic):
    names=b'a.txt\0b.NCA\0';records=[]
    for o,k,no in [(0,3,0),(3,2,6)]:
        r=s.pack('<QQII',o,k,no,0);records.append(r+(bytes(40) if magic==b'HFS0' else b''))
    p.write_bytes(s.pack('<4sIII',magic,2,len(names),0)+b''.join(records)+names+b'abcXY');return p
@pytest.mark.parametrize('magic',[b'PFS0',b'HFS0'])
def test_extract(tmp_path,magic):
    p=image(tmp_path/'p',magic);ls=m.listar(p);assert [e['nome'] for e in ls]==['a.txt','b.NCA'];assert ls[1]['cifrada'] and not ls[0]['cifrada'];o=tmp_path/'out';m.extrair(p,'a.txt',o);assert o.read_bytes()==b'abc'
    with pytest.raises(ValueError):m.extrair(p,'b.NCA',tmp_path/'no')
    with pytest.raises(FileExistsError):m.extrair(p,'a.txt',o)
def test_bad(tmp_path):
    p=image(tmp_path/'p',b'PFS0');p.write_bytes(p.read_bytes()[:-1]);
    with pytest.raises(ValueError):m.listar(p)

def test_sparse_large(tmp_path):
    p=tmp_path/'large';names=b'last\0';header=s.pack('<4sIII',b'PFS0',1,len(names),0)+s.pack('<QQII',5*1024**3,3,0,0)+names
    with p.open('wb') as f:
        f.write(header);f.seek(len(header)+5*1024**3);f.write(b'END')
    assert m.listar(p)==[dict(nome='last',offset=len(header)+5*1024**3,tamanho=3,cifrada=False)]
    o=tmp_path/'out';m.extrair(p,'last',o);assert o.read_bytes()==b'END'

def test_unsafe_name(tmp_path):
    p=tmp_path/'p';names=b'../x\0';p.write_bytes(s.pack('<4sIII',b'PFS0',1,len(names),0)+s.pack('<QQII',0,1,0,0)+names+b'x')
    with pytest.raises(ValueError):m.listar(p)
