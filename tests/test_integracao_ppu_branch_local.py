import struct
import pytest
from dc.ps3_ppu_programa_local import executar_programa

def code(*words): return b''.join(struct.pack('>I',w) for w in words)

def test_branch_salta_instrucao_e_preserva_execucao():
    words=[(14<<26)|(3<<21)|1, (18<<26)|8, (14<<26)|(3<<21)|99, (24<<26)|(3<<21)|(4<<16)|2]
    result=executar_programa(code(*words),[0]*32,bytes(16),limite=8)
    assert result['regs'][3]==1 and result['regs'][4]==3 and result['passos']==3

def test_loop_tem_limite_e_branch_invalido():
    with pytest.raises(ValueError): executar_programa(code(18<<26),[0]*32,bytes(16),limite=3)
    with pytest.raises(ValueError): executar_programa(code((18<<26)|0x100),[0]*32,bytes(16),limite=3)

def test_lwz_stw_e_sequencia_anteriores():
    words=[(14<<26)|(3<<21)|12,(36<<26)|(3<<21),(32<<26)|(4<<21),(24<<26)|(4<<21)|(5<<16)|1]
    result=executar_programa(code(*words),[0]*32,bytes(16),limite=8)
    assert result['regs'][4]==12 and result['regs'][5]==13 and result['memoria'][:4]==bytes([0,0,0,12])
