import struct,hashlib
import pytest
from dc import psarc_toc_v2,psarc_nomes_v2,psarc_leitor_v2,ps3_pkg_v3,sfo_resumo,ps4_pkg_resumo,acervo_carga_estatica

def psarc(p,flags,names):
    files=[names,b'xyz'];end=32+60+2;pos=end; rec=[]
    for i,b in enumerate(files):
        rec.append(bytes(16)+struct.pack('>I',i)+len(b).to_bytes(5,'big')+pos.to_bytes(5,'big'));pos+=len(b)
    p.write_bytes(struct.pack('>4sI4sIIIII',b'PSAR',0x10004,b'zlib',end,30,2,256,flags)+b''.join(rec)+bytes(map(len,files))+b''.join(files));return p
@pytest.mark.parametrize('flags,name,want,query',[(0,b'A.bin\n','A.bin','A.bin'),(1,b'A.bin\n','A.bin','a.BIN'),(2,b'/a.bin\n','a.bin','a.bin'),(2,b'\\dir\\a.bin\n','dir/a.bin','dir/a.bin'),(3,b'/A.bin\n','A.bin','a.bin')])
def test_flags(tmp_path,flags,name,want,query):
    p=psarc(tmp_path/'x',flags,name);assert psarc_toc_v2.ler_com_flags(p)[1]==flags
    assert psarc_nomes_v2.listar(p)[0]['nome']==want
    out=tmp_path/'out';psarc_leitor_v2.extrair(p,query,out);assert out.read_bytes()==b'xyz'
@pytest.mark.parametrize('flags,name',[(4,b'a\n'),(6,b'/a\n'),(8,b'a\n'),(2,b'/../a\n'),(2,b'//a\n'),(2,b'/C:/a\n'),(0,b'/a\n')])
def test_bad_flags(tmp_path,flags,name):
    with pytest.raises(ValueError):psarc_nomes_v2.listar(psarc(tmp_path/'x',flags,name))

def debug_pkg(p,rev=0):
    b=bytearray(640);off=192;data=512; packets=b''.join(struct.pack('>III',i,4,4 if i==2 else i) for i in range(1,11));b[:4]=b'\x7fPKG';struct.pack_into('>HHIIIIQQQ',b,4,rev,1,off,10,192,28,len(b),data,len(b)-data);b[48:84]=b'UP9000-BCUS98232_00-GOWABDPATCH00001';b[off:off+len(packets)]=packets;b[data:]=b'\xff'*(len(b)-data);p.write_bytes(b);return p
@pytest.mark.parametrize('rev',[0,0x8000])
def test_pkg_real_layout(tmp_path,rev):
    p=debug_pkg(tmp_path/'x',rev);r=ps3_pkg_v3.listar(p);assert r['revision']==rev and r['content_type']==4 and r['data_offset']==512 and r['cifrada'] and r['itens'] is None
    b=bytearray(p.read_bytes());struct.pack_into('>I',b,196,500);p.write_bytes(b)
    with pytest.raises(ValueError):ps3_pkg_v3.listar(p)

def test_ps4_clear_only(tmp_path,monkeypatch):
    key=b'TITLE_ID\0';v=b'CUSA03173\0';sfo=struct.pack('<4sIIII',b'\0PSF',0x101,36,36+len(key),1)+struct.pack('<HHIII',0,0x204,len(v),len(v),0)+key+v;png=b'\x89PNG\r\n\x1a\n'+b'fixture only';b=bytearray(128);b[:4]=b'\x7fCNT';struct.pack_into('>I',b,16,3);b[64:100]=b'EP9000-CUSA03173_00-BLOODBORNE0000EU';p=tmp_path/'x';p.write_bytes(b+sfo+png)
    rows=[dict(nome='param.sfo',offset=128,tamanho=len(sfo),cifrada=False),dict(nome='icon0.png',offset=128+len(sfo),tamanho=len(png),cifrada=False),dict(nome='license.dat',offset=999999,tamanho=999,cifrada=True)]
    monkeypatch.setattr(ps4_pkg_resumo.ps4_pkg,'listar',lambda p:rows);out=tmp_path/'out';out.mkdir();r=ps4_pkg_resumo.metadados(p,out);assert r['sfo']['title_id']=='CUSA03173' and r['arquivos']['icon0.png']['sha256']==hashlib.sha256(png).hexdigest();assert set(x.name for x in out.iterdir())=={'icon0.png','param.sfo'}
    with pytest.raises(FileExistsError):ps4_pkg_resumo.metadados(p,out)
    rows[1]['cifrada']=True;rows[1]['offset']=999999;assert 'icon0.png' not in ps4_pkg_resumo.metadados(p)['arquivos']
    assert acervo_carga_estatica.resumir(rows)['grupos']['cifrado']['entradas']==2
