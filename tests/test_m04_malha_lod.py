import pytest
from dc import malha_lod as m
def quad():return dict(vertices=[(0,0,0),(1,0,0),(1,1,0),(0,1,0)],faces=[(0,1,2),(0,2,3)])
def test_colapso():
 r=m.reduzir(quad(),1,.5);assert r['atingiu'] and len(r['faces'])==1 and len(r['vertices'])==3 and r['erro']==.5;assert (.5,0,0) in r['vertices']
def test_limite():
 r=m.reduzir(quad(),1,.49);assert not r['atingiu'] and len(r['faces'])==2 and r['erro']==0
def test_bad():
 with pytest.raises(ValueError):m.reduzir(quad(),0,1)
