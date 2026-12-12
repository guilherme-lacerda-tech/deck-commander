import pytest
from dc import vu1_decode as m
import struct
def test_pairs():
 a=m.decodificar(struct.pack('<IIII',0x8000033c,0x40000000|(15<<21)|(3<<16)|(2<<11)|(1<<6)|0x28,0x400007fe,0x2ff))
 assert a[0]['upper']==dict(op='ADD',fd=1,fs=2,ft=3,mask=15) and a[0]['flags']['E']
 assert a[0]['lower']['op']=='NOP' and a[1]['lower']['alvo']==0 and a[1]['upper']['op']=='NOP'
 assert m.decodificar(struct.pack('<II',0x123,0x800002ff))[0]['lower']['op']=='IMMEDIATE'
 with pytest.raises(ValueError):m.decodificar(b'123')
