import struct as s
import pytest
from dc import sfo_resumo as m
def test_sfo(tmp_path):
    p=tmp_path/'x';key=b'TITLE_ID\0';v=b'BCUS98232\0';p.write_bytes(s.pack('<4sIIII',b'\0PSF',0x101,36,36+len(key),1)+s.pack('<HHIII',0,0x204,len(v),len(v),0)+key+v);assert m.resumir(p)==dict(title_id='BCUS98232',titulo=None,versao=None,categoria=None,campos={'TITLE_ID':'BCUS98232'})
def test_limits(tmp_path):
    p=tmp_path/'x';p.write_bytes(bytes(65537));
    with pytest.raises(ValueError):m.resumir(p)
    p.write_bytes(bytes(20));
    with pytest.raises(ValueError):m.resumir(p)
