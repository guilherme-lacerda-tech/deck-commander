import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    from dc.ps3_ppu_programa_local import executar_programa
    import inspect, pathlib, tempfile
    _src = "import struct\nimport pytest\nfrom dc.ps3_ppu_programa_local import executar_programa\n\ndef code(*words): return b''.join(struct.pack('>I',w) for w in words)\n\ndef test_branch_salta_instrucao_e_preserva_execucao():\n    words=[(14<<26)|(3<<21)|1, (18<<26)|8, (14<<26)|(3<<21)|99, (24<<26)|(3<<21)|(4<<16)|2]\n    result=executar_programa(code(*words),[0]*32,bytes(16),limite=8)\n    assert result['regs'][3]==1 and result['regs'][4]==3 and result['passos']==3\n\ndef test_loop_tem_limite_e_branch_invalido():\n    with pytest.raises(ValueError): executar_programa(code(18<<26),[0]*32,bytes(16),limite=3)\n    with pytest.raises(ValueError): executar_programa(code((18<<26)|0x100),[0]*32,bytes(16),limite=3)\n\ndef test_lwz_stw_e_sequencia_anteriores():\n    words=[(14<<26)|(3<<21)|12,(36<<26)|(3<<21),(32<<26)|(4<<21),(24<<26)|(4<<21)|(5<<16)|1]\n    result=executar_programa(code(*words),[0]*32,bytes(16),limite=8)\n    assert result['regs'][4]==12 and result['regs'][5]==13 and result['memoria'][:4]==bytes([0,0,0,12])\n"
    _ns = {}
    exec(compile(_src, '<oraculo importado test_integracao_ppu_branch_local.py>', 'exec'), _ns)
    _f = _ns['test_branch_salta_instrucao_e_preserva_execucao']
    _f(**{p: pathlib.Path(tempfile.mkdtemp()) for p in inspect.signature(_f).parameters})

def test_ancora_c2():
    import pytest  # noqa: F401
    from dc.ps3_ppu_programa_local import executar_programa
    import inspect, pathlib, tempfile
    _src = "import struct\nimport pytest\nfrom dc.ps3_ppu_programa_local import executar_programa\n\ndef code(*words): return b''.join(struct.pack('>I',w) for w in words)\n\ndef test_branch_salta_instrucao_e_preserva_execucao():\n    words=[(14<<26)|(3<<21)|1, (18<<26)|8, (14<<26)|(3<<21)|99, (24<<26)|(3<<21)|(4<<16)|2]\n    result=executar_programa(code(*words),[0]*32,bytes(16),limite=8)\n    assert result['regs'][3]==1 and result['regs'][4]==3 and result['passos']==3\n\ndef test_loop_tem_limite_e_branch_invalido():\n    with pytest.raises(ValueError): executar_programa(code(18<<26),[0]*32,bytes(16),limite=3)\n    with pytest.raises(ValueError): executar_programa(code((18<<26)|0x100),[0]*32,bytes(16),limite=3)\n\ndef test_lwz_stw_e_sequencia_anteriores():\n    words=[(14<<26)|(3<<21)|12,(36<<26)|(3<<21),(32<<26)|(4<<21),(24<<26)|(4<<21)|(5<<16)|1]\n    result=executar_programa(code(*words),[0]*32,bytes(16),limite=8)\n    assert result['regs'][4]==12 and result['regs'][5]==13 and result['memoria'][:4]==bytes([0,0,0,12])\n"
    _ns = {}
    exec(compile(_src, '<oraculo importado test_integracao_ppu_branch_local.py>', 'exec'), _ns)
    _f = _ns['test_loop_tem_limite_e_branch_invalido']
    _f(**{p: pathlib.Path(tempfile.mkdtemp()) for p in inspect.signature(_f).parameters})
