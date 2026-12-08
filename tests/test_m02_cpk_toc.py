import struct as s
import json, zlib, hashlib
import pytest
from dc import cpk_toc as m
def utf(cols,rows):
    strings=bytearray(b'Table\0');offsets={}
    def strid(x):
        if x not in offsets:offsets[x]=len(strings);strings.extend(x.encode()+b'\0')
        return offsets[x]
    schema=b''.join(bytes([0x50|t])+s.pack('>I',strid(n)) for n,t in cols);body=b'';formats={4:'I',6:'Q',10:'I'}
    for row in rows:
        for (_,t),v in zip(cols,row):body+=s.pack('>'+formats[t],strid(v) if t==10 else v)
    r=32+len(schema);st=r+len(body);d=st+len(strings);width=len(body)//len(rows);return b'@UTF'+s.pack('>IIIIIHHI',d-8,r-8,st-8,d-8,0,len(cols),width,len(rows))+schema+body+strings

def packet(m,b):return m+bytes(4)+s.pack('<Q',len(b))+b
def fixture(p):
    h=packet(b'CPK ',utf([('TocOffset',6),('ContentOffset',6)],[(512,1024)]));t=packet(b'TOC ',utf([('DirName',10),('FileName',10),('FileSize',4),('ExtractSize',4),('FileOffset',6)],[('dir','a.bin',3,9,512)]));b=h.ljust(512,b'\0')+t;b=b.ljust(1024,b'\0')+b'abc';p.write_bytes(b);return p
def test_toc(tmp_path):
    p=fixture(tmp_path/'c');assert m.listar(p)==[dict(nome='dir/a.bin',offset=1024,tamanho=3,tamanho_extraido=9)];p.write_bytes(p.read_bytes()[:-1]);
    with pytest.raises(ValueError):m.listar(p)
def test_encrypted(tmp_path):
    p=fixture(tmp_path/'c');b=bytearray(p.read_bytes());b[16:20]=b'xxxx';p.write_bytes(b)
    with pytest.raises(ValueError,match='(?i)cifrad'):m.listar(p)
