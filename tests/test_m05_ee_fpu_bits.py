import pytest
from dc import ee_fpu_bits as m
import math
def test_bits():
 assert m.decodificar(0x3f800000)==1 and m.decodificar(0xc0000000)==-2
 assert m.decodificar(0x7f800000)==2**128
 assert math.copysign(1,m.decodificar(0x80000001))==-1 and m.decodificar(1)==0
 with pytest.raises(ValueError): m.decodificar(-1)
