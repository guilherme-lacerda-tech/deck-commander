import struct as s
import json, zlib, hashlib
import pytest
from dc import elf_segmentos as m
@pytest.mark.parametrize('bits,fmt',[(32,'>'),(64,'<')])
def test_elf(tmp_path,bits,fmt):
    b=bytearray(256);b[:7]=b'\x7fELF'+bytes([1 if bits==32 else 2,1 if fmt=='<' else 2,1]);s.pack_into(fmt+'H',b,18,8 if bits==32 else 62)
    if bits==32:
        s.pack_into(fmt+'II',b,24,0x1000,52);s.pack_into(fmt+'HHH',b,40,52,32,1);s.pack_into(fmt+'8I',b,52,1,128,0x1000,0,16,32,5,16)
    else:
        s.pack_into(fmt+'QQ',b,24,0x1000,64);s.pack_into(fmt+'HHH',b,52,64,56,1);s.pack_into(fmt+'II6Q',b,64,1,5,128,0x1000,0,16,32,16)
    p=tmp_path/'e';p.write_bytes(b);r=m.resumir(p);assert r['bits']==bits and r['endian']==('little' if fmt=='<' else 'big') and r['entrada']==0x1000 and r['segmentos']==[dict(offset=128,vaddr=0x1000,filesz=16,memsz=32,flags=5)];p.write_bytes(b[:130]);
    with pytest.raises(ValueError):m.resumir(p)
def test_sce(tmp_path):
    p=tmp_path/'e';p.write_bytes(b'SCE\0'+bytes(128));
    with pytest.raises(ValueError):m.resumir(p)
