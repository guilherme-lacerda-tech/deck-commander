import pytest
from dc import dds_mip_encoder as m
import struct
from dc import dds_miniatura
@pytest.mark.parametrize('fmt,bs,cc',[('BC1',8,b'DXT1'),('BC3',16,b'DXT5')])
def test_dds(tmp_path,fmt,bs,cc):
 p,q=tmp_path/'a.dds',tmp_path/'a.png';r=m.gravar(bytes([255,0,0,255])*16,4,4,fmt,p);b=p.read_bytes();assert r['mips']==3 and len(b)==128+bs*3 and b[84:88]==cc and struct.unpack_from('<I',b,28)[0]==3;assert dds_miniatura.converter(p,q)['formato']==fmt;assert q.read_bytes()[:8]==b'\x89PNG\r\n\x1a\n';assert struct.unpack_from('>II',q.read_bytes(),16)==(4,4)
def test_overwrite(tmp_path):
 p=tmp_path/'a.dds';p.write_bytes(b'old')
 with pytest.raises(FileExistsError):m.gravar(bytes([0,0,0,255])*4,2,2,'BC1',p)
 assert p.read_bytes()==b'old'
