import struct as s
import json, zlib, hashlib
import pytest
from dc import pe_secoes as m
@pytest.mark.parametrize('magic,bits',[(0x10b,32),(0x20b,64)])
def test_pe(tmp_path,magic,bits):
    b=bytearray(1024);b[:2]=b'MZ';s.pack_into('<I',b,60,128);b[128:132]=b'PE\0\0';s.pack_into('<HHIIIHH',b,132,0x14c,1,0,0,0,224,0);s.pack_into('<H',b,152,magic);s.pack_into('<I',b,168,0x1000);o=376;b[o:o+8]=b'.text\0\0\0';s.pack_into('<IIII',b,o+8,64,0x1000,32,512);s.pack_into('<I',b,o+36,0x60000020);p=tmp_path/'p';p.write_bytes(b);r=m.resumir(p);assert r==dict(bits=bits,machine=0x14c,entrada_rva=0x1000,secoes=[dict(nome='.text',rva=0x1000,virtual_size=64,offset=512,tamanho=32,flags=0x60000020)]);p.write_bytes(b[:520]);
    with pytest.raises(ValueError):m.resumir(p)
