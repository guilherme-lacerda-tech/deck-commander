import pytest
from dc import r5900_blocos as m
import struct
def test_branch():
 r=m.blocos(struct.pack('<5I',0x10000002,0,0,0,0),0x1000)
 assert r['blocos'][0]==dict(inicio=0x1000,fim=0x1008,alvos=[0x100c,0x1008],delay=0x1004)
 assert [b['inicio'] for b in r['blocos']]==[0x1000,0x1008,0x100c]
def test_jal():
 r=m.blocos(struct.pack('<4I',0x0c000003,0,0,0)); assert r['funcoes']==[0,12]
def test_delay():
 with pytest.raises(ValueError): m.blocos(struct.pack('<I',0x08000000))
 with pytest.raises(ValueError): m.blocos(struct.pack('<II',0x08000001,0))
