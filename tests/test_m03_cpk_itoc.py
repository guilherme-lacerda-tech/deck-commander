import struct as s
import pytest
from dc import cpk_itoc as m
def utf(cols,rows):
    strings=bytearray();names={}
    for k,t in cols:names[k]=len(strings);strings+=k.encode()+b'\0'
    schema=b''.join(bytes([0x50|t])+s.pack('>I',names[k]) for k,t in cols);data=bytearray();rdata=bytearray()
    for row in rows:
        for (k,t),v in zip(cols,row):
            if t==11:rdata+=s.pack('>II',len(data),len(v));data+=v
            else:rdata+=s.pack('>'+{2:'H',4:'I',6:'Q'}[t],v)
    ro=32+len(schema);so=ro+len(rdata);do=so+len(strings);end=do+len(data);w=len(rdata)//len(rows) if rows else 0
    return s.pack('>4sIIIIIHHI',b'@UTF',end-8,ro-8,so-8,do-8,0,len(cols),w,len(rows))+schema+rdata+strings+data
def pkt(m,b):return m+bytes(4)+s.pack('<Q',len(b))+b
def fixture(p,dup=False):
    h=utf([('ItocOffset',6),('ContentOffset',6),('Align',2),('Files',4)],[(512,1024,16,2)])
    lo=utf([('ID',2),('FileSize',2),('ExtractSize',2)],[(5,7,11)]);hi=utf([('ID',2),('FileSize',4),('ExtractSize',4)],[(5 if dup else 2,17,20)]);i=utf([('DataL',11),('DataH',11)],[(lo,hi)]);b=bytearray(1088);h=pkt(b'CPK ',h);i=pkt(b'ITOC',i);b[:len(h)]=h;b[512:512+len(i)]=i;p.write_bytes(b);return p
def test_itoc(tmp_path):
    p=fixture(tmp_path/'x');assert m.listar(p)==[dict(nome='0002',offset=1024,tamanho=17,tamanho_extraido=20),dict(nome='0005',offset=1056,tamanho=7,tamanho_extraido=11)]
def test_duplicate(tmp_path):
    with pytest.raises(ValueError):m.listar(fixture(tmp_path/'x',True))
def test_truncated(tmp_path):
    p=fixture(tmp_path/'x');p.write_bytes(p.read_bytes()[:1057]);
    with pytest.raises(ValueError):m.listar(p)
