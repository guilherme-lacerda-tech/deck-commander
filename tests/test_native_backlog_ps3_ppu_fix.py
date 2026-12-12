import pytest
from dc.ps3_ppu_exec_local import executar

def test_ori_reads_register_zero():
    regs=[0]*32; regs[0]=0x1000
    assert executar((24<<26)|(0<<21)|(4<<16)|0x123, regs)[4] == 0x1123

def test_addi_ra_zero_is_constant_zero():
    regs=[0]*32; regs[0]=0x1000
    assert executar((14<<26)|(4<<21)|1, regs)[4] == 1

def test_invalid_instruction_and_registers_are_rejected():
    for ins, regs in [(-1,[0]*32), (2**32,[0]*32), (True,[0]*32), (14<<26,[0]*31), (14<<26,[True]*32)]:
        with pytest.raises(ValueError): executar(ins, regs)
