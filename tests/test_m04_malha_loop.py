import pytest
from dc import malha_loop as m
def test_boundary():
 r=m.subdividir(dict(vertices=[(0,0,0),(2,0,0),(0,2,0)],faces=[(0,1,2)]));assert len(r['vertices'])==6 and len(r['faces'])==4;assert r['vertices'][0]==(.25,.25,0) and r['vertices'][3]==(1,0,0);assert r['faces']==[(0,3,4),(1,5,3),(2,4,5),(3,5,4)]
def test_interior():
 r=m.subdividir(dict(vertices=[(0,0,0),(2,0,0),(0,2,0),(0,0,2)],faces=[(0,2,1),(0,1,3),(1,2,3),(2,0,3)]));assert len(r['vertices'])==10 and len(r['faces'])==16 and r['vertices'][4]==(.75,.25,.25)
def test_bad():
 with pytest.raises(ValueError):m.subdividir(dict(vertices=[(0,0,0)],faces=[]))
