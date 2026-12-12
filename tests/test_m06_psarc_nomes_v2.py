import pytest
from dc import psarc_nomes_v2 as m
import struct,zlib
def fixture(p,comp=b'zlib',name=b'a.bin\n'):
    dados=[name,b'abc'];end=32+60+2;pos=end; rec=[]
    for i,b in enumerate(dados):
        rec.append(bytes(16)+struct.pack('>I',i)+len(b).to_bytes(5,'big')+pos.to_bytes(5,'big'));pos+=len(b)
    p.write_bytes(struct.pack('>4sI4sIIIII',b'PSAR',0x10004,comp,end,30,2,256,0)+b''.join(rec)+bytes(map(len,dados))+b''.join(dados));return p
def test_names(tmp_path):
    p=fixture(tmp_path/'a',b'lzma');assert m.listar(p)==[dict(nome='a.bin',tamanho=3,offset=100,compressao='lzma',suportado=False)]
    with pytest.raises(ValueError):m.listar(fixture(p,name=b'../bad\n'))
