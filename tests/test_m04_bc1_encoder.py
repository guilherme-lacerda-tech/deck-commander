import pytest
from dc import bc1_encoder as m
import struct
def test_extremos():
 b=m.bloco(bytes([255,0,0,255]*8+[0,0,0,255]*8));a,c,k=struct.unpack('<HHI',b);assert (a,c,k)==(0xf800,0,0x55550000)
def test_tamanho():
 assert len(m.imagem(bytes([1,2,3,255])*15,5,3))==16
def test_alpha():
 with pytest.raises(ValueError):m.bloco(bytes(64))
