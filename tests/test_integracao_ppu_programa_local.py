import struct
import pytest
from dc.ps3_ppu_programa_local import executar_programa

def code(*words): return b''.join(struct.pack('>I',w) for w in words)

def test_programa_integra_instrucoes_e_memoria():
    words=[(14<<26)|(3<<21)|12,(36<<26)|(3<<21),(32<<26)|(4<<21),(24<<26)|(4<<21)|(5<<16)|1]
    registers=[0]*32; memory=bytes(16)
    result=executar_programa(code(*words),registers,memory,limite=8)
    assert result['regs'][3]==12 and result['regs'][4]==12 and result['regs'][5]==13
    assert result['memoria'][:4]==b'\x00\x00\x00\x0c' and result['passos']==4
    assert registers==[0]*32 and memory==bytes(16)

def test_recusa_memoria_fora_dos_limites_e_opcode():
    with pytest.raises(ValueError): executar_programa(code((32<<26)|(3<<21)|16),[0]*32,bytes(16),limite=4)
    with pytest.raises(ValueError): executar_programa(code(0),[0]*32,bytes(16),limite=4)
    with pytest.raises(ValueError): executar_programa(code(14<<26),[0]*32,bytes(16),limite=0)
