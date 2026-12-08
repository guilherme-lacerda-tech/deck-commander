import pytest
from dc import vag_wav as m
import struct,wave
def vag(p):
 h=bytearray(48);h[:4]=b'VAGp';struct.pack_into('>II',h,12,16,22050);p.write_bytes(h+bytes([12,0])+bytes([0x91])*14)
def test_pcm(tmp_path):
 p,q=tmp_path/'a.vag',tmp_path/'a.wav';vag(p);old=p.read_bytes();assert m.converter(p,q)==dict(taxa=22050,canais=1,amostras=28)
 with wave.open(str(q),'rb') as w:assert w.getframerate()==22050 and struct.unpack('<28h',w.readframes(28))==(1,-7)*14
 assert p.read_bytes()==old
def test_exists(tmp_path):
 p,q=tmp_path/'a.vag',tmp_path/'a.wav';vag(p);q.write_bytes(b'old')
 with pytest.raises(FileExistsError):m.converter(p,q)
 assert q.read_bytes()==b'old'
def test_trunc(tmp_path):
 p,q=tmp_path/'a.vag',tmp_path/'a.wav';p.write_bytes(b'bad')
 with pytest.raises(ValueError):m.converter(p,q)
 assert not q.exists()
