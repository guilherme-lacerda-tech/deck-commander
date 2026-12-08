import pytest
from dc import r5900_decode as m
import struct
def test_inteiros():
 d=m.decodificar(0x2528ffff,0x1000); assert (d['op'],d['rs'],d['rt'],d['imm'])==('ADDIU',9,8,-1)
 assert m.decodificar(0x3528ffff)['imm']==65535
 assert m.decodificar(0x012a4021)['op']=='ADDU'
def test_fluxo():
 assert m.decodificar(0x1109fffe,0x1000)['alvo']==0xffc
 assert m.decodificar(0x0c000004,0x8ffffffc)['alvo']==0x90000010
 assert m.decodificar(0x8d280004)['op']=='LW'
def test_sequencia():
 assert [x['op'] for x in m.sequencia(struct.pack('<II',0,0xffffffff))]==['NOP','SD']
 assert m.decodificar(0x48000000)['op']=='UNKNOWN'
 with pytest.raises(ValueError): m.sequencia(b'1')
