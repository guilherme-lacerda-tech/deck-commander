import pytest
from dc import malha_obj_export as m
def test_tri():
 assert m.exportar(dict(vertices=[(0,0,0),(1,0,0),(0,1,0)],faces=[(0,1,2)]))=='v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n'
def test_pts():assert m.exportar(dict(vertices=[(1,2,3)],faces=[]))=='v 1 2 3\n'
def test_bad():
 with pytest.raises(ValueError):m.exportar(dict(vertices=[(0,0,0)],faces=[(0,0,2)]))
