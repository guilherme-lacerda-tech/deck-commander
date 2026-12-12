import pytest
from dc import psarc_toc_v2 as m
import struct
def fixture(p):
    end=63; r=bytes(16)+struct.pack('>I',0)+(256).to_bytes(5,'big')+end.to_bytes(5,'big')
    p.write_bytes(struct.pack('>4sI4sIIIII',b'PSAR',0x10004,b'zlib',end,30,1,256,0)+r+b'\0'+b'x'*256);return p
def test_table(tmp_path):
    p=fixture(tmp_path/'a');assert m.ler(p)==dict(compressao='zlib',bloco=256,entradas=[dict(tamanho=256,offset=63,blocos=[(63,256,256)])]);p.write_bytes(p.read_bytes()[:-1])
    with pytest.raises(ValueError):m.ler(p)
