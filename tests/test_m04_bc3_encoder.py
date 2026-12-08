import pytest
from dc import bc3_encoder as m
def test_alpha():
 b=m.bloco(bytes([255,0,0,255]*8+[255,0,0,0]*8));assert b[:2]==bytes([255,0]);assert int.from_bytes(b[2:8],'little')==sum(1<<(3*i) for i in range(8,16));assert len(b)==16
def test_constante():
 b=m.bloco(bytes([0,0,0,120])*16);assert b[:8]==bytes([120,120])+bytes(6)
def test_imagem():
 assert len(m.imagem(bytes([1,2,3,0])*9,3,3))==16
 with pytest.raises(ValueError):m.imagem(b'',1,1)
