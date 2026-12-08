import pytest
from dc import malha_normais as m
def test_normal():assert m.normais(dict(vertices=[(0,0,0),(2,0,0),(0,2,0),(1,1,1)],faces=[(0,1,2)]))==[(0,0,1)]*3+[(0,0,0)]
def test_invert():assert m.normais(dict(vertices=[(0,0,0),(1,0,0),(0,1,0)],faces=[(0,2,1)]))==[(0,0,-1)]*3
def test_bad():
 with pytest.raises(ValueError):m.normais(dict(vertices=[(0,0,0)],faces=[(0,1,2)]))
