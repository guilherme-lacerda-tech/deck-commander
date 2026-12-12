import struct as s
import pytest
from dc import ps3_disco as m
B=2048
def rec(name,lba,size,flag=0):
    b=bytearray(33+len(name)+(len(name)%2==0));b[0]=len(b);s.pack_into('<I',b,2,lba);s.pack_into('>I',b,6,lba);s.pack_into('<I',b,10,size);s.pack_into('>I',b,14,size);b[25]=flag;b[32]=len(name);b[33:33+len(name)]=name;return b
def image(p,encrypted=False):
    b=bytearray(32*B);s.pack_into('>IIIIII',b,0,2,0,0,22,28,31);o=16*B;b[o:o+7]=b'\1CD001\1';b[o+40:o+72]=b'PS3VOLUME'.ljust(32,b' ');s.pack_into('<I',b,o+80,32);s.pack_into('>I',b,o+84,32);s.pack_into('<H',b,o+128,B);s.pack_into('>H',b,o+130,B);r=rec(b'\0',20,B,2);b[o+156:o+156+len(r)]=r;d=rec(b'PS3_GAME',21,B,2);b[20*B:20*B+len(d)]=d
    key=b'TITLE_ID\0';v=b'BCUS98232\0';sf=s.pack('<4sIIII',b'\0PSF',0x101,36,36+len(key),1)+s.pack('<HHIII',0,0x204,len(v),len(v),0)+key+v
    lba=23 if encrypted else 22;d=rec(b'PARAM.SFO;1',lba,len(sf));b[21*B:21*B+len(d)]=d;b[lba*B:lba*B+len(sf)]=sf;p.write_bytes(b);return p
def test_info(tmp_path):
    p=image(tmp_path/'x');r=m.info(p);assert r['volume']=='PS3VOLUME' and r['blocos']==32 and r['bloco_bytes']==2048 and r['param_sfo'] and r['title_id']=='BCUS98232';assert r['regioes']==[dict(inicio=0,fim=22,cifrada=False),dict(inicio=23,fim=27,cifrada=True),dict(inicio=28,fim=31,cifrada=False)]
def test_recusa(tmp_path):
    p=image(tmp_path/'x',True)
    with pytest.raises(ValueError,match='cifrada'):m.info(p)
    with pytest.raises(ValueError,match='cifrada'):m.ler_claro(p,23*B-1,2)
    assert m.ler_claro(p,28*B,3)==bytes(3)
def test_mapa_ruim(tmp_path):
    p=image(tmp_path/'x');b=bytearray(p.read_bytes());s.pack_into('>I',b,16,21);p.write_bytes(b)
    with pytest.raises(ValueError):m.info(p)
