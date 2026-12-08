import pytest
from dc import iso_arvore_v2 as m
from dc import iso_raiz_v2
import struct
def rec(n,lba,size,flag=0):
    b=bytearray(33+len(n)+(len(n)%2==0));b[0]=len(b);struct.pack_into('<I',b,2,lba);struct.pack_into('>I',b,6,lba);struct.pack_into('<I',b,10,size);struct.pack_into('>I',b,14,size);b[25]=flag;b[32]=len(n);b[33:33+len(n)]=n;return b
def image(p):
    b=bytearray(25*2048);at=16*2048;b[at:at+7]=b'\1CD001\1';r=rec(b'\0',20,4096,2);b[at+156:at+156+len(r)]=r
    d=rec(b'DIR',22,2048,2);b[21*2048:21*2048+len(d)]=d
    d=rec(b'A.BIN;1',23,3);b[22*2048:22*2048+len(d)]=d;p.write_bytes(b);return p
def test_nested(tmp_path):
    p=image(tmp_path/'i');assert m.localizar(p,'dir/a.bin')['lba']==23
    for n in ('../a','DIR//A','C:/x','DIR/missing'):
        with pytest.raises(ValueError):m.localizar(p,n)
