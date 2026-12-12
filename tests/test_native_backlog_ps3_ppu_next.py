import pytest
from dc.ps3_ppu_exec_local import executar

def test_addis_and_ori():
    regs=[0]*32
    regs[3]=2
    assert executar((15<<26)|(4<<21)|(3<<16)|0xffff, regs)[4] == (2-65536) % 2**64
    regs[3]=0x12340000
    assert executar((24<<26)|(3<<21)|(4<<16)|0x5678, regs)[4] == 0x12345678

def test_addi_retained():
    assert executar((14<<26)|(1<<21)|7,[0]*32)[1] == 7
