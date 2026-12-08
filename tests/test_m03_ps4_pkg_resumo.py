import struct as s
import pytest
from dc import ps4_pkg_resumo as m
def fixture(p):
    b=bytearray(256);b[:4]=b'\x7fCNT';s.pack_into('>I',b,16,2);b[64:100]=b'EP9000-CUSA03173_00-BLOODBORNE0000EU';key=b'TITLE_ID\0APP_VER\0';v=b'CUSA03173\0';w=b'01.09\0';sf=s.pack('<4sIIII',b'\0PSF',0x101,52,52+len(key),2)+s.pack('<HHIII',0,0x204,len(v),len(v),0)+s.pack('<HHIII',9,0x204,len(w),len(w),len(v))+key+v+w;b[128:128+len(sf)]=sf;p.write_bytes(b);return [dict(nome='param.sfo',offset=128,tamanho=len(sf),cifrada=False),dict(nome='image',offset=999999,tamanho=999,cifrada=True)]
def test_summary(tmp_path,monkeypatch):
    p=tmp_path/'x';rows=fixture(p);monkeypatch.setattr(m.ps4_pkg,'listar',lambda p:rows,raising=False);r=m.resumir(p);assert r==dict(content_id='EP9000-CUSA03173_00-BLOODBORNE0000EU',entry_count=2,title_id='CUSA03173',versao='01.09',entradas_cifradas=1)
    rows[0]['cifrada']=True;rows[0]['offset']=999999;r=m.resumir(p);assert r['title_id'] is None and r['versao'] is None and r['entradas_cifradas']==2

def test_invalid_clear(tmp_path,monkeypatch):
    p=tmp_path/'x';rows=fixture(p);rows[0]['offset']=999999;monkeypatch.setattr(m.ps4_pkg,'listar',lambda p:rows,raising=False)
    with pytest.raises(ValueError):m.resumir(p)
