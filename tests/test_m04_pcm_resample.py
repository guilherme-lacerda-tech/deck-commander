import pytest
from dc import pcm_resample as m
def test_linear():
 assert m.converter([0,100],1,2)==[0,50,100,100]
def test_estereo():
 assert m.converter([0,100,100,0],1,2,2)==[0,100,50,50,100,0,100,0]
def test_invalido():
 with pytest.raises(ValueError):m.converter([1,2,3],2,1,2)
