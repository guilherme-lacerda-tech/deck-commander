import pytest
from dc import psarc_leitor_v2 as m
import struct,zlib
def fixture(p,comp=b'zlib'):
    files=[b'a.bin\nb.bin\n',b'X'*256+b'end',b'xyz']; blocks=[];recs=[];end=32+90+4;pos=end
    for f in files:
        start=len(blocks);off=pos
        for i in range(0,len(f),256):
            b=f[i:i+256];c=zlib.compress(b) if comp==b'zlib' else b
            if len(c)>=len(b):c=b
            blocks.append(c);pos+=len(c)
        recs.append(bytes(16)+struct.pack('>I',start)+len(f).to_bytes(5,'big')+off.to_bytes(5,'big'))
    p.write_bytes(struct.pack('>4sI4sIIIII',b'PSAR',0x10004,comp,end,30,3,256,0)+b''.join(recs)+bytes(len(b)%256 for b in blocks)+b''.join(blocks));return p
def test_full(tmp_path):
    p=fixture(tmp_path/'a');before=p.read_bytes(); assert [(e['nome'],e['tamanho']) for e in m.listar(p)]==[('a.bin',259),('b.bin',3)]
    out=tmp_path/'out';assert m.extrair(p,'a.bin',out)==str(out);assert out.read_bytes()==b'X'*256+b'end'
    with pytest.raises(FileExistsError):m.extrair(p,'a.bin',out)
    assert p.read_bytes()==before;p.write_bytes(before[:-1])
    with pytest.raises(ValueError):m.listar(p)
def test_lzma(tmp_path):
    p=fixture(tmp_path/'a',b'lzma');assert not m.listar(p)[0]['suportado']
    with pytest.raises(ValueError):m.extrair(p,'a.bin',tmp_path/'o')

# Oráculo original, import redirecionado à rota alternativa (sem alterar original).
import struct as s
import json, zlib, hashlib
import pytest
from dc import psarc_leitor_v2 as m
def fixture_original(p,comp=b'zlib',bad=False):
    files=[b'a.bin\nb.bin\n',b'X'*256+b'end',b'xyz'];blocks=[];recs=[];end=32+90+2*4;pos=end
    for f in files:
        start=len(blocks);o=pos
        for i in range(0,len(f),256):
            b=f[i:i+256];c=zlib.compress(b) if comp==b'zlib' else b
            if len(c)>=len(b):c=b
            blocks.append(c);pos+=len(c)
        recs.append(bytes(16)+s.pack('>I',start)+len(f).to_bytes(5,'big')+o.to_bytes(5,'big'))
    # block size 256 => one-byte lengths; 0 = full block
    end=32+90+4; delta=4
    recs=[r[:25]+(int.from_bytes(r[25:],'big')-delta).to_bytes(5,'big') for r in recs]
    p.write_bytes(s.pack('>4sI4sIIIII',b'PSAR',0x10004,comp,end,30,3,256,0)+b''.join(recs)+bytes(len(b)%256 for b in blocks)+b''.join(blocks))
    if bad:p.write_bytes(p.read_bytes()[:-1])
    return p

def test_list_extract(tmp_path):
    p=fixture_original(tmp_path/'x'); before=p.read_bytes();ls=m.listar(p)
    assert [(e['nome'],e['tamanho']) for e in ls]==[('a.bin',259),('b.bin',3)]
    out=tmp_path/'out';m.extrair(p,'a.bin',out);assert out.read_bytes()==b'X'*256+b'end'
    with pytest.raises(FileExistsError):m.extrair(p,'a.bin',out)
    assert p.read_bytes()==before

def test_lzma_original(tmp_path):
    p=fixture_original(tmp_path/'x',b'lzma');assert not m.listar(p)[0]['suportado']
    with pytest.raises(ValueError):m.extrair(p,'a.bin',tmp_path/'o')
def test_truncado(tmp_path):
    with pytest.raises(ValueError):m.listar(fixture_original(tmp_path/'x',bad=True))
