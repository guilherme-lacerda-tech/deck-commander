import pytest
from dc import xvag_cabecalho as m
import struct
@pytest.mark.parametrize('e,flag',[('>',1),('<',0)])
def test_header(tmp_path,e,flag):
 p=tmp_path/'a.xvag';b=bytearray(80);b[:4]=b'XVAG';b[8]=flag;struct.pack_into(e+'I',b,4,80);b[32:36]=b'fmat';struct.pack_into(e+'8I',b,36,28,2,6,1234,1234,1,48000,999);p.write_bytes(b);assert m.resumir(p)==dict(endian='big' if flag else 'little',offset_dados=80,canais=2,codec=6,amostras=1234,taxa=48000,bytes_declarados=999)
def test_trunc(tmp_path):
 p=tmp_path/'a';p.write_bytes(b'XVAG')
 with pytest.raises(ValueError):m.resumir(p)
