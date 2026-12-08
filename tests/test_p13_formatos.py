import hashlib,struct,zlib
from pathlib import Path
import pytest
from dc import gow_wad_ps3 as wad,gtf_dds as gtf,xvag_cabecalho as xvag,psarc_recursivo as psarc


def tag(tag,kind,name,data=b'',declared=None):
    s=len(data) if declared is None else declared
    return struct.pack('>HHI56s',tag,kind,s,name.encode())+data+b'\0'*(-len(data)%16)

@pytest.mark.parametrize('version',[20,21])
def test_wad_tree(tmp_path,version):
    path=tmp_path/'BAS100.WAD';path.write_bytes(tag(version,0,'WAD_Bas1',b'12345678')+tag(0,0,'EntityCount',declared=123456)+tag(2,0,'group')+tag(1,22,'texture',b'abc')+tag(1,88,'animation',b'123456789')+tag(3,0,'group')+tag(22,0,'heap'))
    b=path.read_bytes();r=wad.ler(path);assert r['versao']==version and len(r['entradas'])==7
    assert r['entradas'][1]['tamanho']==0 and r['entradas'][1]['campo_tamanho']==123456
    assert r['entradas'][3]['grupos']==['group'] and r['inventario']['textura']['bytes']==3
    assert b[r['entradas'][3]['offset']:r['entradas'][3]['offset']+3]==b'abc' and not r['avisos']
    assert path.read_bytes()==b

@pytest.mark.parametrize('bad',[b'bad',tag(21,0,'bad'),tag(21,0,'WAD_A',b'a')[:-1],tag(21,0,'WAD_A')+tag(3,0,'no group'),tag(21,0,'WAD_A')+tag(1,22,'tex',b'a',declared=200)])
def test_wad_malformed(tmp_path,bad):
    p=tmp_path/'x';p.write_bytes(bad)
    with pytest.raises(ValueError):wad.ler(p)

def test_wad_limits(tmp_path):
    p=tmp_path/'x';p.write_bytes(tag(21,0,'WAD_X')+tag(2,0,'a')+tag(2,0,'b'))
    with pytest.raises(ValueError):wad.ler(p,max_entradas=2)
    with pytest.raises(ValueError):wad.ler(p,max_profundidade=1)

def test_ts_hypotheses(tmp_path):
    w=tmp_path/'a.WAD';t=tmp_path/'a.TS';w.write_bytes(tag(21,0,'WAD_X')+tag(7,0,'stream',struct.pack('>IIII',5,10,10000,100)));t.write_bytes(b'\x00'*80)
    r=wad.candidatos_ts(w,t);assert len(r['candidatos'])==1 and r['candidatos'][0]['ts_offset']==5 and not r['vinculo_confirmado']
    v=wad.validar_ts(w,t,r['candidatos']);assert v['todas_no_intervalo'] and v['referencias'][0]['campo_confirmado'] and not v['vinculo_confirmado']
    v=wad.validar_ts(w,t,[dict(r['candidatos'][0],ts_offset=7)]);assert not v['todas_no_intervalo']
    v=wad.validar_ts(w,t,[dict(tag_offset=0,ts_offset=79,tamanho=2)]);assert not v['todas_no_intervalo']
    assert t.read_bytes()==b'\x00'*80

@pytest.mark.parametrize('head,want',[(bytes.fromhex('000b000b00000004')+b'DC_WAD_C','DCB'),(bytes.fromhex('0022005800000000')+b'ANM_igc_','AS'),(b'PSAR\0\1\0\4zlib','PSARC'),(b'ANM_igc_',None)])
def test_aux(tmp_path,head,want):
    p=tmp_path/'x';p.write_bytes(head);assert wad.identificar_auxiliar(p)['tipo']==want


def gtf_file(p,fmt,w,h,raw,*,mips=1,pitch=0,version=0x020101ff,remap=0xaae4,dim=2,cube=0):
    attr=struct.pack('>IIIBBBBIHHHBBII',7,128,len(raw),fmt,mips,dim,cube,remap,w,h,1,0,0,pitch,0)
    head=struct.pack('>III',version,len(raw),1)+attr
    p.write_bytes(head.ljust(128,b'\0')+raw);return p

@pytest.mark.parametrize('fmt,fourcc,n',[(0xa6,b'DXT1',8),(0xa7,b'DXT3',16),(0xa8,b'DXT5',16)])
def test_gtf_bc_linear(tmp_path,fmt,fourcc,n):
    raw=bytes(range(n))*4;p=gtf_file(tmp_path/'a.gtf',fmt,8,8,raw,pitch=2*n,version=0x020200ff);out=tmp_path/'x.dds';old=p.read_bytes();r=gtf.converter(p,out);b=out.read_bytes()
    assert b[:4]==b'DDS ' and b[84:88]==fourcc and b[128:]==raw and r['bytes_dds']==len(b) and p.read_bytes()==old
    with pytest.raises(FileExistsError):gtf.converter(p,out)
    assert out.read_bytes()==b

def test_gtf_argb_pitch(tmp_path):
    a=b'\xff\x11\x22\x33';b=b'\xaa\x44\x55\x66';p=gtf_file(tmp_path/'a',0xa5,1,2,a+b'pad!'+b+b'pad!',pitch=8);out=tmp_path/'out';gtf.converter(p,out)
    assert out.read_bytes()[128:]==b'\x33\x22\x11\xff\x66\x55\x44\xaa'
    assert struct.unpack_from('<I',out.read_bytes(),20)[0]==4

def test_gtf_mips(tmp_path):
    p=gtf_file(tmp_path/'a',0xa6,8,8,b'x'*40,mips=2,pitch=16);out=tmp_path/'out';gtf.converter(p,out);assert out.stat().st_size==168 and struct.unpack_from('<I',out.read_bytes(),28)[0]==2

def test_gtf_swizzled_rect(tmp_path):
    # explicit index mapping for a 4x2 grid: Morton = 0,1,4,5,2,3,6,7.
    src=b''.join(bytes([255,i,0,0]) for i in range(8));p=gtf_file(tmp_path/'a',0x85,4,2,src);out=tmp_path/'out';gtf.converter(p,out)
    assert list(out.read_bytes()[130::4])==[0,1,4,5,2,3,6,7]

def test_gtf_swizzled_bc(tmp_path):
    src=b''.join(bytes([i])*8 for i in range(8));p=gtf_file(tmp_path/'a',0x86,16,8,src);out=tmp_path/'out';gtf.converter(p,out)
    assert list(out.read_bytes()[128::8])==[0,1,4,5,2,3,6,7]

@pytest.mark.parametrize('kwargs',[{'remap':0},{'cube':1},{'dim':3},{'pitch':7},{'version':1}])
def test_gtf_unsupported(tmp_path,kwargs):
    d={'pitch':8};d.update(kwargs);p=gtf_file(tmp_path/'a',0xa6,4,4,b'12345678',**d);out=tmp_path/'out'
    with pytest.raises(ValueError):gtf.converter(p,out)
    assert not out.exists()

def test_gtf_np2_reject(tmp_path):
    p=gtf_file(tmp_path/'a',0x85,3,2,b'\0'*24);out=tmp_path/'out'
    with pytest.raises(ValueError):gtf.converter(p,out)
    assert not out.exists()


def xvag_file(p,endian,code,extra=b'',*,channels=2):
    def chunk(id,b):return id+struct.pack(endian+'I',len(b))+b
    data=chunk(b'fmat',struct.pack(endian+'7I',channels,code,280,280,2,48000,32))+extra
    offset=32+len(data);h=b'XVAG'+struct.pack(endian+'I',offset)+bytes([1 if endian=='>' else 0,0,0,0x60])+bytes(20)
    p.write_bytes(h+data+b'\0'*32);return p
@pytest.mark.parametrize('endian',['>','<'])
def test_xvag_vag(tmp_path,endian):
    p=xvag_file(tmp_path/'a',endian,6);r=xvag.ler(p);assert r['codec']=='PS-ADPCM' and r['canais']==2 and r['taxa_hz']==48000 and r['quadros_estimados']==10 and r['interleave_bytes']==32 and not r['decodificado']
@pytest.mark.parametrize('code,name,extra,frame,interleave',[(8,'MPEG',b'mpin'+struct.pack('>I',32)+bytes(28)+struct.pack('>I',417),417,834),(9,'ATRAC9',b'a9in'+struct.pack('>I',8)+struct.pack('>2I',128,256),128,256)])
def test_xvag_codec(tmp_path,code,name,extra,frame,interleave):
    r=xvag.ler(xvag_file(tmp_path/'x','>',code,extra));assert r['codec']==name and r['bytes_quadro']==frame and r['interleave_bytes']==interleave

def test_xvag_invalid(tmp_path):
    p=xvag_file(tmp_path/'a','>',6,channels=0)
    with pytest.raises(ValueError):xvag.ler(p)
    p=xvag_file(p,'>',8)
    with pytest.raises(ValueError):xvag.ler(p)
    p.write_bytes(b'XVAG'+b'\0'*28)
    with pytest.raises(ValueError):xvag.ler(p)


def make_psarc(files,flags=0):
    # Build PSARC with multiple raw/zlib blocks and 40-bit entry fields.
    names=''.join(n+'\n' for n,b in files).encode(); allfiles=[names]+[b for n,b in files]; blocks=[]; records=[];block_size=256
    for raw in allfiles:
        start=len(blocks)
        for pos in range(0,len(raw),block_size):
            b=raw[pos:pos+block_size];z=zlib.compress(b);blocks.append(z if len(z)<len(b) else b)
        records.append((start,len(raw)))
    end=32+len(records)*30+len(blocks);pos=end;rec=[]
    for start,size in records:
        rec.append(bytes(16)+struct.pack('>I',start)+size.to_bytes(5,'big')+pos.to_bytes(5,'big'));pos+=sum(map(len,blocks[start:start+(size+255)//256]))
    return struct.pack('>4sI4sIIIII',b'PSAR',0x10004,b'zlib',end,30,len(records),block_size,flags)+b''.join(rec)+bytes(len(b)%256 for b in blocks)+b''.join(blocks)

def test_nested_psarc(tmp_path):
    inner=make_psarc([('/sound.xvag',b'XVAG'+b'x'*1000)],flags=2);outer=make_psarc([('not_named_streams',inner),('plain.txt',b'hello')]);p=tmp_path/'outer.psarc';p.write_bytes(outer);tmp=tmp_path/'scratch';tmp.mkdir()
    r=psarc.inventario(p,workspace=tmp);assert r['arquivos_psarc']==2 and r['arquivos_contados']==3 and r['completo'];assert ['not_named_streams','sound.xvag'] in [x['caminho'] for x in r['arquivos']];assert p.read_bytes()==outer and not list(tmp.iterdir())
    for kwargs in ({'max_depth':0},{'max_nested_bytes':4},{'max_probe_bytes':4}):
        r=psarc.inventario(p,workspace=tmp,**kwargs);assert not r['completo'] and r['ignorados'] and not list(tmp.iterdir())
    with pytest.raises(ValueError):psarc.inventario(p,max_entries=1)
    with pytest.raises(ValueError):psarc.inventario(p,max_block_refs=1)

def test_nested_psarc_bad_flags(tmp_path):
    p=tmp_path/'x';p.write_bytes(make_psarc([('a',b'a')],flags=4))
    with pytest.raises(ValueError):psarc.inventario(p)


def test_gtf_d8r8g8b8_alfa_um(tmp_path):
    # GoW III INTRO/BOOT*.GTF: formato 0x9E linear, remap 0xA9E4 (alfa ONE); byte D ignorado.
    raw=bytes([0x12,0x10,0x20,0x30])*4;p=tmp_path/'d.gtf';gtf_file(p,0x9e|0x20,2,2,raw,pitch=8,remap=0xa9e4)
    out=tmp_path/'d.dds';gtf.converter(p,out);b=out.read_bytes()[128:]
    assert b==bytes([0x30,0x20,0x10,0xff])*4
    p2=tmp_path/'e.gtf';gtf_file(p2,0x9e|0x20,2,2,raw,pitch=8,remap=0xaae4)
    with pytest.raises(ValueError):gtf.converter(p2,tmp_path/'e.dds')


def test_wad_v14_popheap_tipos_e_ts(tmp_path):
    # GoW III real: v0x14 tem PopHeap=21 e textura tipo 13; DDS embutido sem o mip 0, que está no .TS no offset u32 BE +60.
    dds=bytearray(b'DDS '+struct.pack('<31I',124,0x81007,8,8,32,0,2,*([0]*11),32,4,int.from_bytes(b'DXT1','little'),0,0,0,0,0,0x401008,0,0,0,0))
    emb=b'\x11'*8   # mip 1 (4x4) = 1 bloco DXT1
    pay=struct.pack('>HH56sII8s',1,7,b'TXA.dds',0,1,b'\0'*8)+bytes(dds)+emb
    w=tmp_path/'R_X.WAD';w.write_bytes(tag(20,0,'WAD_R_X',b'12345678')+tag(1,13,'TXA.dds',pay)+tag(21,0,'PopHeap'))
    t=tmp_path/'R_X.TS';t.write_bytes(b'\x22'*32)   # mip 0 (8x8) = 4 blocos
    r=wad.ler(w);assert r['versao']==20 and r['entradas'][2]['tag_nome']=='pop_heap' and r['inventario']['textura']['entradas']==1
    v=wad.texturas_ts(w,t);assert v['vinculo_confirmado'] and v['texturas'][0]['bytes_ts']==32
    out=wad.extrair_textura(w,t,'TXA.dds',tmp_path/'a.dds');b=(tmp_path/'a.dds').read_bytes()
    assert b[128:160]==b'\x22'*32 and b[160:]==emb
    t.write_bytes(b'\x22'*40);assert not wad.texturas_ts(w,t)['vinculo_confirmado']


def test_aux_enquadramento(tmp_path):
    p=tmp_path/'a.AS';p.write_bytes(tag(34,88,'ANM_harpy',b'x'*20));a=wad.identificar_auxiliar(p)
    assert a['tipo']=='AS' and a['variante']=='anm' and a['estrutura_confirmada']
    p.write_bytes(tag(34,88,'ANM_h',b'x')+tag(2,0,'GroupStart')+tag(1,22,'TX.dds',b'a')+tag(3,0,'GroupEnd'));a=wad.identificar_auxiliar(p)
    assert a['variante']=='anm+wad' and a['texturas']==1 and a['estrutura_confirmada']
    d=tmp_path/'a.DCB';d.write_bytes(b''.join(tag(11+i,11,'DC_WAD_R_X',b'abcd') for i in range(5)));assert wad.identificar_auxiliar(d)['estrutura_confirmada']
    d.write_bytes(d.read_bytes()[:-3]);assert not wad.identificar_auxiliar(d)['estrutura_confirmada']
