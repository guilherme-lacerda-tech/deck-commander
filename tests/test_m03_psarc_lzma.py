import struct as s,lzma
import pytest
from dc import psarc_lzma as m
def fixture(p,bad=False):
    names=b'a.bin\n';raw=b'X'*256;comp=lzma.compress(raw,format=lzma.FORMAT_ALONE);comp=comp[:-1] if bad else comp;end=32+60+2;pos=end
    r=lambda i,x,o:bytes(16)+s.pack('>I',i)+x.to_bytes(5,'big')+o.to_bytes(5,'big')
    p.write_bytes(s.pack('>4sI4sIIIII',b'PSAR',0x10004,b'lzma',end,30,2,256,0)+r(0,len(names),pos)+r(1,len(raw),pos+len(names))+bytes([len(names),len(comp)])+names+comp);return p
def test_lzma(tmp_path):
    p=fixture(tmp_path/'x');o=tmp_path/'o';before=p.read_bytes();assert m.listar(p)[0]['suportado'];m.extrair(p,'a.bin',o);assert o.read_bytes()==b'X'*256 and p.read_bytes()==before
    with pytest.raises(FileExistsError):m.extrair(p,'a.bin',o)
def test_bad(tmp_path):
    p=fixture(tmp_path/'x',True);o=tmp_path/'o'
    with pytest.raises(ValueError):m.extrair(p,'a.bin',o)
    assert not o.exists()
