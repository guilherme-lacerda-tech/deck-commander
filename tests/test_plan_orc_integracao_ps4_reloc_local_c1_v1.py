import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    from dc.ps4_elf_map_local import aplicar_relocacoes
    import inspect, pathlib, tempfile
    _src = "import pytest\nimport struct\nfrom dc.ps4_elf_map_local import aplicar_relocacoes, mapear\n\ndef test_relative_64_em_copia():\n    image={'entry':0x1000,'segments':[{'vaddr':0x2000,'data':bytes(16),'permissions':'rw'}], 'game_executed':False}\n    result=aplicar_relocacoes(image,[{'offset':0x2004,'type':8,'addend':0x30}],base=0x1000)\n    assert result['segments'][0]['data'][4:12] == (0x1030).to_bytes(8,'little')\n    assert image['segments'][0]['data']==bytes(16) and result['game_executed'] is False\n\ndef test_protege_limites_permissoes_e_tipo():\n    ro={'entry':0,'segments':[{'vaddr':0x2000,'data':bytes(16),'permissions':'rx'}], 'game_executed':False}\n    with pytest.raises(ValueError): aplicar_relocacoes(ro,[{'offset':0x2000,'type':8,'addend':0}],base=0)\n    rw={'entry':0,'segments':[{'vaddr':0x2000,'data':bytes(16),'permissions':'rw'}], 'game_executed':False}\n    with pytest.raises(ValueError): aplicar_relocacoes(rw,[{'offset':0x200c,'type':8,'addend':0}],base=0)\n    with pytest.raises(ValueError): aplicar_relocacoes(rw,[{'offset':0x2000,'type':1,'addend':0}],base=0)\n\ndef test_mapeamento_original_continua_funcionando(tmp_path):\n    p=tmp_path/'fixture.elf'; b=bytearray(256); b[:7]=b'\\x7fELF'+bytes([2,1,1]); struct.pack_into('<H',b,18,62)\n    struct.pack_into('<QQ',b,24,0x1000,64); struct.pack_into('<HHH',b,52,64,56,1)\n    struct.pack_into('<II6Q',b,64,1,5,128,0x1000,0,4,8,16); b[128:132]=b'ABCD'; p.write_bytes(b)\n    image=mapear(p)\n    assert image['entry']==0x1000 and image['segments'][0]['data']==b'ABCD'+bytes(4)\n"
    _ns = {}
    exec(compile(_src, '<oraculo importado test_integracao_ps4_reloc_local.py>', 'exec'), _ns)
    _f = _ns['test_relative_64_em_copia']
    _f(**{p: pathlib.Path(tempfile.mkdtemp()) for p in inspect.signature(_f).parameters})
