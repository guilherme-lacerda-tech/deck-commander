import pytest
from dc import ps2_gs_swizzle as m
import struct
def test_ct32():
 b=struct.pack('<2048I',*range(2048));r=struct.unpack('<2048I',m.deswizzle(b,64,32,'PSMCT32'));assert r[:10]==(0,1,4,5,8,9,12,13,64,65);assert r[64]==2 and r[8*64]==128 and len(set(r))==2048
def test_t8():
 b=bytes(range(256))*32;r=m.deswizzle(b,128,64,'PSMT8');assert list(r[:16])==[0,4,16,20,32,36,48,52,2,6,18,22,34,38,50,54];assert list(r[256:264])==[33,37,49,53,1,5,17,21];assert r[4*128]==96
def test_t4():
 b=bytearray(8192);b[0]=0x21;b[4]=0x43;b[32]=0x65;b[1]=0x87;r=m.deswizzle(bytes(b),128,128,'PSMT4');assert (r[0],r[1],r[4],r[8],r[2*128+4])==(1,3,5,7,2);assert len(r)==16384
def test_invalido():
 with pytest.raises(ValueError):m.deswizzle(b'0'*8192,32,32,'PSMCT32')
