import pytest
from dc import malha_tangentes as m
def tri():return dict(vertices=[(0,0,0),(1,0,0),(0,1,0)],faces=[(0,1,2)])
def test_t():assert m.tangentes(tri(),[(0,0),(1,0),(0,1)])==[(1,0,0,1)]*3
def test_mirror():assert m.tangentes(tri(),[(0,0),(1,0),(0,-1)])==[(1,0,0,-1)]*3
def test_degen():
 assert m.tangentes(tri(),[(0,0)]*3)==[(0,0,0,1)]*3
 with pytest.raises(ValueError):m.tangentes(tri(),[])
