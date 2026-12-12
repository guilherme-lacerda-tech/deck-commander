import struct as s
import json, zlib, hashlib
import pytest
from dc import dds_miniatura as m
def dds(p,w,h,cc,payload):
    b=bytearray(128);b[:4]=b'DDS ';s.pack_into('<I',b,4,124);s.pack_into('<II',b,12,h,w);s.pack_into('<I',b,76,32);b[84:88]=cc;p.write_bytes(b+payload);return p
def png(p):
    b=p.read_bytes();assert b[:8]==b'\x89PNG\r\n\x1a\n';pos=8;ids=[];hdr=None
    while pos<len(b):
        n=s.unpack_from('>I',b,pos)[0];t=b[pos+4:pos+8];data=b[pos+8:pos+8+n];assert s.unpack_from('>I',b,pos+8+n)[0]==zlib.crc32(t+data)&0xffffffff;pos+=12+n
        if t==b'IHDR':hdr=s.unpack('>IIBBBBB',data)
        if t==b'IDAT':ids.append(data)
        if t==b'IEND':break
    w,h,depth,ct,_,_,_=hdr;assert (depth,ct)==(8,6);raw=zlib.decompress(b''.join(ids));assert len(raw)==h*(1+4*w)
    # Accept all PNG filters, reconstruct bytes independently.
    rows=[];prev=[0]*(4*w)
    for y in range(h):
        line=raw[y*(4*w+1):(y+1)*(4*w+1)];f=line[0];row=[]
        for i,v in enumerate(line[1:]):
            a=row[i-4] if i>=4 else 0;b=prev[i];c=prev[i-4] if i>=4 else 0;p=a+b-c;pa,pb,pc=abs(p-a),abs(p-b),abs(p-c);q=a if pa<=pb and pa<=pc else b if pb<=pc else c;row.append((v+[0,a,b,(a+b)//2,q][f])&255)
        rows.extend(tuple(row[i:i+4]) for i in range(0,len(row),4));prev=row
    return w,h,rows
def test_bc1(tmp_path):
    p=dds(tmp_path/'d',3,2,b'DXT1',s.pack('<HHI',0,0xffff,0b11100100));o=tmp_path/'p';assert m.converter(p,o)==dict(largura=3,altura=2,formato='BC1');w,h,r=png(o);assert (w,h)==(3,2);assert r[:3]==[(0,0,0,255),(255,255,255,255),(127,127,127,255)]
    with pytest.raises(FileExistsError):m.converter(p,o)
def test_bc3(tmp_path):
    alpha=bytes([0,200])+(6|(7<<3)|(2<<6)).to_bytes(6,'little');p=dds(tmp_path/'d',4,4,b'DXT5',alpha+s.pack('<HHI',0,0xf800,0xffffffff));o=tmp_path/'p';m.converter(p,o);_,_,r=png(o);assert r[:3]==[(170,0,0,0),(170,0,0,255),(170,0,0,40)]
def test_truncated(tmp_path):
    p=dds(tmp_path/'d',4,4,b'DXT5',bytes(8));o=tmp_path/'p';
    with pytest.raises(ValueError):m.converter(p,o)
    assert not o.exists()
