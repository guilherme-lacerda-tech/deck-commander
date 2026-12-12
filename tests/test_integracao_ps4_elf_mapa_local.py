import struct
import pytest
from dc.ps4_elf_map_local import mapear

def fixture(path,flags=5,machine=62):
    b=bytearray(256); b[:7]=b'\x7fELF'+bytes([2,1,1]); struct.pack_into('<H',b,18,machine)
    struct.pack_into('<QQ',b,24,0x1000,64); struct.pack_into('<HHH',b,52,64,56,1)
    struct.pack_into('<II6Q',b,64,1,flags,128,0x1000,0,4,8,16); b[128:132]=b'ABCD'; path.write_bytes(b)

def test_carregador_e_memoria_em_conjunto(tmp_path):
    path=tmp_path/'fixture.elf'; fixture(path); result=mapear(path)
    assert result['entry']==0x1000 and result['game_executed'] is False
    assert result['segments'][0]['vaddr']==0x1000 and result['segments'][0]['data']==b'ABCD'+bytes(4)

def test_recusa_wx_e_arquitetura_incompativel(tmp_path):
    p=tmp_path/'fixture.elf'; fixture(p,flags=7)
    with pytest.raises(ValueError): mapear(p)
    fixture(p,machine=8)
    with pytest.raises(ValueError): mapear(p)
