import pytest
from dc import mipmap_rgba as m
def test_media():
 r=m.niveis(bytes([0,0,0,255,100,100,100,255,200,200,200,255,100,100,100,255]),2,2);assert r[-1]==(1,1,bytes([100,100,100,255]))
def test_impar():
 r=m.niveis(bytes([0,0,0,255,0,0,0,255,255,0,0,255]),3,1);assert r[-1][2]==bytes([85,0,0,255])
def test_invalido():
 with pytest.raises(ValueError):m.niveis(b'1',1,1)
