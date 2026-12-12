import struct as s
import json, zlib, hashlib
import pytest
from dc import audio_info as m
def test_wav(tmp_path):
    fmt=s.pack('<HHIIHH',1,2,8000,32000,4,16);body=b'WAVE'+b'JUNK'+s.pack('<I',1)+b'x\0'+b'fmt '+s.pack('<I',16)+fmt+b'data'+s.pack('<I',32)+bytes(32);p=tmp_path/'w';p.write_bytes(b'RIFF'+s.pack('<I',len(body))+body);assert m.info(p)==dict(formato='wav',canais=2,taxa=8000,amostras=8,duracao=.001);p.write_bytes(p.read_bytes()[:-1]);
    with pytest.raises(ValueError):m.info(p)
def test_vag(tmp_path):
    b=bytearray(80);b[:4]=b'VAGp';s.pack_into('>II',b,12,32,28000);p=tmp_path/'v';p.write_bytes(b);assert m.info(p)==dict(formato='vag',canais=1,taxa=28000,amostras=56,duracao=.002)
