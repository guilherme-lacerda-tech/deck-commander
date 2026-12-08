import pytest
from dc import ee_fpu_ops as m
def test_ops():
 assert m.operar('ADD',0x3f800000,0x40000000)==0x40400000
 assert m.operar('MUL',0x40000000,0xbf800000)==0xc0000000
 assert m.operar('DIV',0x3f800000,0x80000000)==0xffffffff
 assert m.operar('SUB',0x3f800000,0x3f800000)==0
 with pytest.raises(ValueError):m.operar('BAD',0,0)
