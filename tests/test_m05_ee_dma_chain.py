import pytest
from dc import ee_dma_chain as m
def tag(i,q=0,a=0):return (q|(i<<28)|(a<<32)).to_bytes(16,'little')
def test_chain():
 mem=tag(5,1,64)+bytes(16)+tag(7)+bytes(16)+tag(6,1)+bytes(16)
 assert m.planejar(mem,0)==[dict(tag=0,offset=16,tamanho=16),dict(tag=64,offset=80,tamanho=16),dict(tag=32,offset=48,tamanho=0)]
 with pytest.raises(ValueError):m.planejar(tag(2,0,0),0)
 with pytest.raises(ValueError):m.planejar(tag(7,1),0)
