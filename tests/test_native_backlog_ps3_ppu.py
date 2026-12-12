import pytest
from dc.ps3_ppu_exec_local import executar

def test_addi_and_sign_extension():
    regs = [0] * 32
    regs[3] = 8
    instruction = (14 << 26) | (4 << 21) | (3 << 16) | 0xfffe
    assert executar(instruction, regs)[4] == 6
    assert regs[4] == 0

def test_addi_zero_base_and_wrap():
    regs = [0] * 32
    regs[0] = 100
    instruction = (14 << 26) | (5 << 21) | 0xffff
    assert executar(instruction, regs)[5] == 0xffffffffffffffff

def test_unknown_instruction_and_bad_registers():
    with pytest.raises(ValueError): executar(0, [0] * 32)
    with pytest.raises(ValueError): executar(14 << 26, [0] * 31)
