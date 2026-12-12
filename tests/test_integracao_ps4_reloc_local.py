import pytest
import struct
from dc.ps4_elf_map_local import aplicar_relocacoes, mapear

def test_relative_64_em_copia():
    image={'entry':0x1000,'segments':[{'vaddr':0x2000,'data':bytes(16),'permissions':'rw'}], 'game_executed':False}
    result=aplicar_relocacoes(image,[{'offset':0x2004,'type':8,'addend':0x30}],base=0x1000)
    assert result['segments'][0]['data'][4:12] == (0x1030).to_bytes(8,'little')
    assert image['segments'][0]['data']==bytes(16) and result['game_executed'] is False

def test_protege_limites_permissoes_e_tipo():
    ro={'entry':0,'segments':[{'vaddr':0x2000,'data':bytes(16),'permissions':'rx'}], 'game_executed':False}
    with pytest.raises(ValueError): aplicar_relocacoes(ro,[{'offset':0x2000,'type':8,'addend':0}],base=0)
    rw={'entry':0,'segments':[{'vaddr':0x2000,'data':bytes(16),'permissions':'rw'}], 'game_executed':False}
    with pytest.raises(ValueError): aplicar_relocacoes(rw,[{'offset':0x200c,'type':8,'addend':0}],base=0)
    with pytest.raises(ValueError): aplicar_relocacoes(rw,[{'offset':0x2000,'type':1,'addend':0}],base=0)

def test_mapeamento_original_continua_funcionando(tmp_path):
    p=tmp_path/'fixture.elf'; b=bytearray(256); b[:7]=b'\x7fELF'+bytes([2,1,1]); struct.pack_into('<H',b,18,62)
    struct.pack_into('<QQ',b,24,0x1000,64); struct.pack_into('<HHH',b,52,64,56,1)
    struct.pack_into('<II6Q',b,64,1,5,128,0x1000,0,4,8,16); b[128:132]=b'ABCD'; p.write_bytes(b)
    image=mapear(p)
    assert image['entry']==0x1000 and image['segments'][0]['data']==b'ABCD'+bytes(4)
