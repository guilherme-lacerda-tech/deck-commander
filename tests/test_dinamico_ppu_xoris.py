import pytest
from dc.ps3_ppu_exec_local import executar

def test_ori_gpr_zero_e_addi_existentes():
 r=[0]*32; r[0]=0x1000
 assert executar((24<<26)|(4<<16)|0x123,r)[4] == 0x1123
 assert executar((14<<26)|(4<<21)|1,r)[4] == 1
 r[3]=2
 assert executar((15<<26)|(4<<21)|(3<<16)|0xffff,r)[4] == (2-65536) % 2**64

def test_opcode_25():
 r=[0]*32; r[0]=0x5a1234567890abcd; original=r[:]
 result=executar((25<<26)|(4<<16)|0x91a5,r)
 assert result[4] == (0x5a1234567890abcd | (0x91a5 << 16))
 assert r == original

def test_opcode_26():
 r=[0]*32; r[0]=0x5a1234567890abcd; original=r[:]
 result=executar((26<<26)|(4<<16)|0x91a5,r)
 assert result[4] == (0x5a1234567890abcd ^ (0x91a5 << 0))
 assert r == original

def test_opcode_27():
 r=[0]*32; r[0]=0x5a1234567890abcd; original=r[:]
 result=executar((27<<26)|(4<<16)|0x91a5,r)
 assert result[4] == (0x5a1234567890abcd ^ (0x91a5 << 16))
 assert r == original

def test_entrada_invalida():

 with pytest.raises(ValueError): executar(-1,[0]*32)
