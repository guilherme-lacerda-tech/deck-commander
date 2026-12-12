import struct as s
import json, zlib, hashlib
import pytest
from dc import n64_normalizar as m
@pytest.mark.parametrize('kind,n',[('z64',1),('v64',2),('n64',4)])
def test_orders(tmp_path,kind,n):
    z=bytes.fromhex('80371240')+bytes(range(60));b=b''.join(z[i:i+n][::-1] for i in range(0,len(z),n));p=tmp_path/'i';p.write_bytes(b);o=tmp_path/'o';assert m.normalizar(p,o)==dict(formato=kind,bytes=64,sha256=hashlib.sha256(z).hexdigest());assert o.read_bytes()==z and p.read_bytes()==b
    with pytest.raises(FileExistsError):m.normalizar(p,o)
def test_invalid(tmp_path):
    p=tmp_path/'i';p.write_bytes(bytes.fromhex('80371240')+bytes(61));
    with pytest.raises(ValueError):m.normalizar(p,tmp_path/'o')
