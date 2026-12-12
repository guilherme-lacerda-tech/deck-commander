import pytest
from dc import ps2_clut as m
def test_csm1():
 p=bytes(c for i in range(256) for c in (i,1,2,128));a=m.paleta(p,1);assert [a[i][0] for i in (7,8,15,16,23,24,40)]==[7,16,23,8,15,24,48]
def test_csm2():
 p=bytes(range(64));assert m.aplicar(bytes([2,0]),m.paleta(p,2))==p[8:12]+p[:4]
def test_limite():
 with pytest.raises(ValueError):m.paleta(b'0'*64,1)
 with pytest.raises(ValueError):m.aplicar(b'\x10',[(0,0,0,0)]*16)
