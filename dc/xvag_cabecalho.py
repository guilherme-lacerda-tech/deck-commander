"""XVAG metadata only; based on documented vgmstream XVAG chunk semantics."""
import os,struct

def ler(path,*,max_header=1_048_576):
    if type(max_header)is not int or not 32<=max_header<=4*1024**2:raise ValueError('limite XVAG inválido')
    with open(path,'rb') as f:
        total=os.fstat(f.fileno()).st_size; h=f.read(32)
        if len(h)!=32 or h[:4]!=b'XVAG':raise ValueError('XVAG inválido')
        be=bool(h[8]&1); endian='>' if be else '<'; start=struct.unpack_from(endian+'I',h,4)[0]
        if not 32<=start<=min(total,max_header):raise ValueError('offset XVAG inválido')
        body=f.read(start-32)
    if len(body)!=start-32:raise ValueError('cabeçalho truncado')
    pos=0;chunks={};descs=[]
    while pos<len(body):
        if body[pos:pos+4]==b"\0"*4 or len(body)-pos<4:
            if not any(body[pos:]):break
            raise ValueError("terminador/padding XVAG inválido")
        if len(body)-pos<8 or len(descs)>=4096:raise ValueError('chunk XVAG inválido')
        name=body[pos:pos+4];size=struct.unpack_from(endian+'I',body,pos+4)[0];end=pos+8+size
        if end>len(body):raise ValueError('chunk XVAG fora do cabeçalho')
        if name in (b'fmat',b'mpin',b'a9in'):
            if name in chunks:raise ValueError('chunk XVAG repetido')
            chunks[name]=body[pos+8:end]
        descs.append({'id':name.decode('ascii','replace'),'offset':pos+32,'tamanho':size}); pos=end if name in (b'fmat',b'mpin',b'a9in') else (end+3)&~3
        if pos>len(body):raise ValueError('alinhamento inválido')
    fmat=chunks.get(b'fmat',b'')
    if len(fmat)<28 or 28<len(fmat)<36:raise ValueError('fmat ausente/incompleto')
    ch,code,samples,second,factor,rate,declared=struct.unpack_from(endian+'7I',fmat)
    if not 1<=ch<=64 or not 1000<=rate<=384000 or not 1<=factor<=1_048_576 or samples>0x7fffffff:raise ValueError('metadados XVAG inválidos')
    subs,layers=struct.unpack_from(endian+'2I',fmat,28) if len(fmat)>=36 else (1,1)
    if not 1<=subs<=65536 or not 1<=layers<=ch:raise ValueError('camadas XVAG inválidas')
    codec={6:'PS-ADPCM',7:'PS-ADPCM estendido',8:'MPEG',9:'ATRAC9'}.get(code,'desconhecido')
    frame_bytes=frame_samples=interleave=None
    if code in (6,7):frame_bytes=16;frame_samples=28;interleave=factor*16
    elif code==8:
        b=chunks.get(b'mpin',b'')
        if len(b)<32:raise ValueError('mpin ausente/incompleto')
        frame_bytes=struct.unpack_from(endian+'I',b,28)[0]
        if not 1<=frame_bytes<=1_048_576:raise ValueError('quadro MPEG inválido')
        interleave=frame_bytes*factor
    elif code==9:
        b=chunks.get(b'a9in',b'')
        if len(b)<8:raise ValueError('a9in ausente/incompleto')
        frame_bytes,frame_samples=struct.unpack_from(endian+'2I',b)
        if not 1<=frame_bytes<=1_048_576 or not 1<=frame_samples<=1_048_576:raise ValueError('quadro ATRAC9 inválido')
        interleave=frame_bytes*factor
    return {'codec':codec,'codec_id':code,'canais':ch,'taxa_hz':rate,'amostras_declaradas':samples,'amostras_secundarias':second,'duracao_s':samples/rate,'bytes_quadro':frame_bytes,'amostras_quadro':frame_samples,'quadros_estimados':(samples+frame_samples-1)//frame_samples if frame_samples else None,'fator_interleave':factor,'interleave_bytes':interleave,'subsons':subs,'camadas':layers,'endian':'BE' if be else 'LE','versao':h[11],'offset_dados':start,'bytes_dados_declarados':declared,'bytes_dados_disponiveis':total-start,'chunks':descs,'decodificado':False}


# API publicada em M04-20 (oráculo tests/test_m04_xvag_cabecalho.py, usada por audio_fabrica): preservada sem mudança.
def resumir(caminho):
    from pathlib import Path
    p=Path(caminho)
    with p.open('rb') as f:b=f.read(68)
    if len(b)!=68 or b[:4]!=b'XVAG' or b[32:36]!=b'fmat':raise ValueError('XVAG inválido')
    e='>' if b[8]&1 else '<';o=struct.unpack_from(e+'I',b,4)[0];s,c,k,n,n2,factor,t,z=struct.unpack_from(e+'8I',b,36)
    if s<28 or not 40+s<=o<=p.stat().st_size or not 1<=c<=32 or not 1<=t<=384000 or not n:raise ValueError('fmat inválido')
    return dict(endian='big' if e=='>' else 'little',offset_dados=o,canais=c,codec=k,amostras=n,taxa=t,bytes_declarados=z)
