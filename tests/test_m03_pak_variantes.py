import struct as s,hashlib
import pytest
from dc import pak_variantes as m
def fixture(p,v,ln,enc=False,frozen=False):
    b=b'index';footer=bytes(16)+bytes([enc])+s.pack('<IIQQ',0x5a6f12e1,v,0,len(b))+hashlib.sha1(b).digest();footer+=bytes([frozen]) if v==9 else b'';p.write_bytes(b+footer.ljust(ln,b'\0'));return p
@pytest.mark.parametrize('tag,v,n',[('8A',8,189),('8B',8,221),('9',9,222)])
def test_variants(tmp_path,monkeypatch,tag,v,n):
    monkeypatch.setattr(m.pak_indice,'listar',lambda p:dict(nomes=['a'],mount='/'),raising=False);p=fixture(tmp_path/'x',v,n);r=m.resumir(p);assert r['variante']==tag and r['suportado'] and r['nomes']==['a']
def test_opaque(tmp_path,monkeypatch):
    def fail(p):raise AssertionError('nao deve ler indice')
    monkeypatch.setattr(m.pak_indice,'listar',fail,raising=False)
    for enc,frozen in [(True,False),(False,True)]:
        p=fixture(tmp_path/'x',9,222,enc,frozen);r=m.resumir(p);assert not r['suportado'] and r['nomes'] is None and r['cifrada']==enc and r['congelado']==frozen

def test_hash(tmp_path):
    p=fixture(tmp_path/'x',8,189);b=bytearray(p.read_bytes());b[0]=88;p.write_bytes(b)
    with pytest.raises(ValueError):m.resumir(p)
