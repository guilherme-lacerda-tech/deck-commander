import pytest
from dc import epx2 as m
def test_canto():
 a=[[0,1,0],[1,9,2],[0,2,0]];r=m.escalar(a);assert [x[2:4] for x in r[2:4]]==[[1,9],[9,2]];assert a[1][1]==9
def test_borda():
 assert m.escalar([[7]])==[[7,7],[7,7]]
def test_invalido():
 with pytest.raises(ValueError):m.escalar([[1],[2,3]])
