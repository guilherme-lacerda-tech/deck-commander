import struct as s
import json, zlib, hashlib
import pytest
from dc import pak_indice as m
def fs(x):
    b=x.encode()+b'\0';return s.pack('<i',len(b))+b
def footer(v,o,b,length,encrypted=False):
    out=bytes(16)+bytes([encrypted])+s.pack('<IIQQ',0x5a6f12e1,v,o,len(b))+hashlib.sha1(b).digest();return out+bytes(length-len(out))
@pytest.mark.parametrize('v,length',[(8,189),(8,221),(9,222)])
def test_legacy(tmp_path,v,length):
    b=fs('../../../Game/')+s.pack('<I',1)+fs('a/b')+bytes(24)+bytes(1 if length==189 else 4)+bytes(20)+bytes(5);p=tmp_path/'p';p.write_bytes(b+footer(v,0,b,length));assert m.listar(p)==dict(versao=v,mount='../../../Game/',nomes=['a/b']);p.write_bytes(b+footer(v,0,b,length,True));
    with pytest.raises(ValueError,match='(?i)cifrad'):m.listar(p)
@pytest.mark.parametrize('v',[10,11])
def test_fdi(tmp_path,v):
    fdi=s.pack('<I',1)+fs('/dir/')+s.pack('<I',2)+fs('a')+s.pack('<i',0)+fs('gone')+s.pack('<i',-2147483648);b=fs('/')+s.pack('<IQIIQQ',2,0,0,1,0,len(fdi))+hashlib.sha1(fdi).digest()+bytes(8);p=tmp_path/'p';p.write_bytes(fdi+b+footer(v,len(fdi),b,221));assert m.listar(p)==dict(versao=v,mount='/',nomes=['dir/a']);p.write_bytes(b'X'+p.read_bytes()[1:]);
    with pytest.raises(ValueError):m.listar(p)
