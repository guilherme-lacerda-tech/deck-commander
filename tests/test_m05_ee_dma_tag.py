import pytest
from dc import ee_dma_tag as m
def test_tag():
 x=3|(5<<28)|(1<<31)|(0x120<<32)
 assert m.decodificar(x.to_bytes(16,'little'))==dict(qwc=3,id=5,addr=0x120,irq=True,spr=False)
 with pytest.raises(ValueError):m.decodificar(b'0')
 with pytest.raises(ValueError):m.decodificar((1<<32).to_bytes(16,'little'))
