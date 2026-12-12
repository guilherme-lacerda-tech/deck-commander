"""Read-only PS3 GoW WAD tag inventory. No payload extraction or repacking.
Layout: community description (ResHax topic 19156) and observed root tags.
0x14 support assumes same 64-byte header as 0x15; real corpus validation required.
"""
from pathlib import Path
import os, struct
from collections import defaultdict

# Tipos por versão, conferidos nos prefixos de nome do acervo real (GoW III v0x14, Ascension v0x15):
# v0x14: 13 TX*.dds, 52 ANM_, 82 MG_/MDL_, 86 MAT_, 119 dbg; v0x15: 22 TX*.dds, 88 ANM_, 117 MG_, 119 MAT_, 131 MDL_.
# 22 em v0x14 não aparece no acervo; mantido como textura por compatibilidade com o oráculo sintético.
TIPOS_VERSAO={20:{13:'textura',22:'textura',52:'animacao',82:'modelo',86:'material',119:'debug'},
              21:{22:'textura',88:'animacao',117:'malha',119:'material',131:'modelo'}}
TIPOS=TIPOS_VERSAO[21]
TIPO_TEXTURA={20:(13,),21:(22,)}  # v0x14 tipo 22 real = ESC_ (não textura)
# Tags: v0x14 raiz=20 e PopHeap=21; v0x15 raiz=21, PopHeap=22, GoStreamInfo=7 (observado nas amostras reais).
TAGS_VERSAO={20:{0:'marcador',1:'arquivo',2:'grupo_inicio',3:'grupo_fim',20:'raiz_v14',21:'pop_heap',25:'debug_inicio',26:'debug_fim'},
             21:{0:'marcador',1:'arquivo',2:'grupo_inicio',3:'grupo_fim',7:'stream_info',21:'raiz_v15',22:'pop_heap'}}
TAGS={0:'marcador',1:'arquivo',2:'grupo_inicio',3:'grupo_fim',7:'stream_info',20:'raiz_v14',21:'raiz_v15',22:'pop_heap'}

def _read(f,n):
    b=f.read(n)
    if len(b)!=n:raise ValueError('WAD truncado')
    return b

def ler(path,*,max_entradas=100_000,max_profundidade=128):
    if not 1<=max_entradas<=500_000 or not 1<=max_profundidade<=256:raise ValueError('limites inválidos')
    with open(path,'rb') as f:
        total=os.fstat(f.fileno()).st_size; pos=0; entries=[]; parents=[]; version=None; root=None
        groups=defaultdict(lambda:{'entradas':0,'bytes':0}); warnings=[]; pad_sujo=[]
        while pos<total:
            f.seek(pos)
            if total-pos<64:
                if total-pos<=15 and not any(_read(f,total-pos)):break
                raise ValueError('cabeçalho WAD truncado')
            if len(entries)>=max_entradas:raise ValueError('limite de entradas WAD')
            header=_read(f,64); tag,kind,declared=struct.unpack_from('>HHI',header)
            name_bytes=header[8:]; name=name_bytes.split(b'\0',1)[0].decode('utf-8','replace')
            if version==20 and tag==21:pass  # PopHeap em v0x14
            elif tag in (20,21):
                if version is not None or any(e['tag']!=0 for e in entries) or kind!=0 or not name.startswith('WAD_'):raise ValueError('raiz WAD inválida')
                version=tag;root=name
            elif version is None and tag!=0:raise ValueError('raiz WAD ausente')
            size=0 if tag==0 else declared; data_off=pos+64; end=data_off+size; next_off=(end+15)&~15
            if end>total or next_off>total:raise ValueError('entrada WAD fora do arquivo')
            # Padding must be null; no heuristics to skip to another marker.
            f.seek(end)
            if any(_read(f,next_off-end)):
                # GoW III (v0x14) tem resíduo no alinhamento após alguns payloads de textura cujo DDS fecha exato no
                # tamanho declarado: registrado como aviso, sem mudar o alinhamento nem pular bytes. v0x15 segue estrito.
                if version!=20:raise ValueError('padding WAD não nulo')
                pad_sujo.append(pos)
            if tag==3:
                if not parents:raise ValueError('fim de grupo sem início')
                parents.pop()
            if tag==2 and len(parents)>=max_profundidade:raise ValueError('profundidade WAD excedida')
            category=TIPOS_VERSAO[version].get(kind,'desconhecido') if kind else 'estrutura'
            if tag==7 and version==21:category='stream_info'
            e={'tag':tag,'tag_nome':TAGS_VERSAO[version].get(tag,'desconhecida'),'tipo':kind,'categoria':category,'nome':name,'nome_hex':name_bytes.split(b'\0',1)[0].hex(),'cabecalho_offset':pos,'offset':data_off,'tamanho':size,'campo_tamanho':declared,'grupos':list(parents)}
            entries.append(e);group=groups[category];group['entradas']+=1;group['bytes']+=size
            if tag==2:parents.append(name)
            pos=next_off
        if version is None:raise ValueError('raiz WAD ausente')
        if parents:warnings.append('grupos sem fechamento: '+str(len(parents)))
        if pad_sujo:warnings.append('padding não nulo em %d registros (v0x14), 1º em %#x'%(len(pad_sujo),pad_sujo[0]))
        return {'versao':version,'nome':root,'bytes':total,'entradas':entries,'inventario':dict(groups),'avisos':warnings,'layout':'tags BE de 64 bytes, alinhamento 16; validar com acervo real'}


def validar_ts(wad,ts,referencias,*,max_refs=100_000):
    """Validate proposed triples and optionally their actual BE-u32 field pair.
    Bounds and byte matching are necessary, not proof of semantic linkage.
    """
    w,t=Path(wad),Path(ts)
    if w.stem.casefold()!=t.stem.casefold():raise ValueError('nomes-base divergentes')
    if t.suffix.lower()!='.ts' or w.suffix.lower()!='.wad' or not 1<=max_refs<=100000:raise ValueError('extensões/limite inválidos')
    info=ler(w); indexed={e['cabecalho_offset']:e for e in info['entradas']}; total=t.stat().st_size; results=[]
    with w.open('rb') as f:
        for i,r in enumerate(referencias):
            if i>=max_refs:raise ValueError('limite de referências')
            req={'tag_offset','ts_offset','tamanho'}
            if not isinstance(r,dict) or not req<=set(r) or set(r)-req-{'campo_offset','hipotese','semantica_confirmada'} or any(type(r[k])is not int for k in req):raise ValueError('referência inválida')
            e=indexed.get(r['tag_offset']);off=r['ts_offset'];n=r['tamanho'];field=r.get('campo_offset');match=None
            reasons=[]
            if not e or e['tag']!=7:reasons.append('tag não é GoStreamInfo')
            if off<0 or n<=0 or off>total or n>total-off:reasons.append('intervalo fora do TS')
            if field is not None:
                match=False
                if type(field)is int and e and e['tag']==7 and 0<=field<=e['tamanho']-8 and field%4==0:
                    f.seek(e['offset']+field);match=struct.unpack('>II',_read(f,8))==(off,n)
                if not match:reasons.append('par u32 não confirmado no WAD')
            results.append(dict(r,valida_intervalo=not reasons,campo_confirmado=match,erros=reasons,semantica_confirmada=False))
    return {'ts_bytes':total,'referencias':results,'todas_no_intervalo':bool(results) and all(r['valida_intervalo'] for r in results),'vinculo_confirmado':False}


def candidatos_ts(wad,ts,*,max_payload=4096,max_refs=4096):
    """Read small GoStreamInfo payloads. Report adjacent BE u32 pairs that fit TS.
    Explicitly hypotheses: no offset units or structure assumed/proven.
    """
    w,t=Path(wad),Path(ts)
    if w.stem.casefold()!=t.stem.casefold() or t.suffix.lower()!='.ts':raise ValueError('TS não correspondente')
    if not 8<=max_payload<=65536 or not 1<=max_refs<=100000:raise ValueError('limites inválidos')
    total=t.stat().st_size; out=[];truncated=False
    with w.open('rb') as f:
        for e in ler(w)['entradas']:
            if e['tag']!=7 or e['tamanho']>max_payload:continue
            f.seek(e['offset']);raw=_read(f,e['tamanho'])
            for p in range(0,len(raw)-7,4):
                off,n=struct.unpack_from('>II',raw,p)
                if n and off<=total and n<=total-off:
                    if len(out)>=max_refs:truncated=True;break
                    out.append({'tag_offset':e['cabecalho_offset'],'campo_offset':p,'ts_offset':off,'tamanho':n,'hipotese':'u32 BE adjacentes, bytes','semantica_confirmada':False})
            if truncated:break
    return {'candidatos':out,'truncado':truncated,'vinculo_confirmado':False}


def _registros(f,total,max_registros):
    """Sequência de registros de 64 bytes (tag 0 sem payload), alinhada a 16. Retorna (registros, fim_exato)."""
    pos=0;out=[]
    while pos+64<=total:
        if len(out)>=max_registros:return out,False
        f.seek(pos);h=_read(f,64);tag,kind,declared=struct.unpack_from('>HHI',h)
        size=0 if tag==0 else declared;end=pos+64+size
        if end>total:return out,False
        out.append({'tag':tag,'tipo':kind,'nome':h[8:].split(b'\0',1)[0].decode('latin1'),'offset':pos+64,'tamanho':size})
        pos=(end+15)&~15
    return out,pos==total


def identificar_auxiliar(path,*,max_registros=200_000):
    """DCB/AS do Ascension: mesmo enquadramento de registros do WAD, sem raiz.
    DCB: registros tag 11.. tipo 11 com nome DC_WAD_<wad>. AS: 1º registro tag 34 tipo 88 (ANM_<nome>); variante
    'anm' (só a animação) ou 'anm+wad' (seguida de grupos/recursos de WAD, p.ex. FURY310.AS).
    Confirma enquadramento (fim exato), não a semântica dos payloads."""
    with open(path,'rb') as f:
        b=f.read(16);total=os.fstat(f.fileno()).st_size
        if b.startswith(b'\x00\x0b\x00\x0b') and b[8:15]==b'DC_WAD_':kind='DCB'
        elif b.startswith(b'\x00\x22\x00\x58') and b[8:12]==b'ANM_':kind='AS'
        elif b.startswith(b'PSAR\x00\x01\x00\x04zlib'):kind='PSARC'
        else:kind=None
        r={'tipo':kind,'cabecalho_hex':b.hex(),'identificacao':'assinatura + enquadramento de registros','estrutura_confirmada':False}
        if kind in ('DCB','AS') and total>=64:
            regs,exato=_registros(f,total,max_registros)
            r.update(registros=len(regs),enquadramento_exato=exato,nome=regs[0]['nome'] if regs else None)
            if kind=='DCB':r['estrutura_confirmada']=exato and all(x['tipo']==11 and x['nome'].startswith('DC_WAD_') for x in regs)
            else:
                r['variante']='anm' if len(regs)==1 else 'anm+wad'
                r['texturas']=sum(1 for x in regs if x['tag']==1 and x['tipo']==22)
                r['estrutura_confirmada']=exato
    return r


def _dds_bytes(w,h,mips,fourcc,faces=1):
    bpb={b'DXT1':8,b'DXT3':16,b'DXT5':16}.get(fourcc);t=0
    for i in range(mips):
        ww,hh=max(w>>i,1),max(h>>i,1);t+=((ww+3)//4)*((hh+3)//4)*bpb if bpb else ww*hh*4
    return t*faces


def _textura(raw):
    """Payload de textura do WAD: u16 1, u16 7, nome[56], u32 offset no TS, u32 mips embutidos, 8 bytes, DDS completo
    (cabeçalho com as dimensões cheias) sem os mips maiores quando estes estão no TS."""
    i=raw.find(b'DDS ',68,100)
    if i<0 or raw[i+4:i+8]!=b'\x7c\x00\x00\x00' or len(raw)<i+128:raise ValueError('DDS embutido ausente')
    h,w=struct.unpack_from('<II',raw,i+12);mips=max(struct.unpack_from('<I',raw,i+28)[0],1);fourcc=raw[i+84:i+88]
    caps2=struct.unpack_from('<I',raw,i+112)[0];faces=6 if caps2&0x200 else 1
    off,emb=struct.unpack_from('>II',raw,60)
    if fourcc not in (b'DXT1',b'DXT3',b'DXT5') and struct.unpack_from('<I',raw,i+88)[0]!=32:raise ValueError('formato DDS não suportado')
    if fourcc not in (b'DXT1',b'DXT3',b'DXT5'):fourcc=b'RGBA'
    cheio=_dds_bytes(w,h,mips,fourcc,faces);embutido=len(raw)-i-128
    return dict(dds_offset=i,largura=w,altura=h,mips=mips,formato=fourcc.decode(),faces=faces,ts_offset=None if off>=0xFFFFFFF0 else off,ts_offset_bruto=off,
                mips_embutidos=None if emb>=0xFFFFFFF0 else emb,bytes_embutidos=embutido,bytes_cheios=cheio,bytes_ts=cheio-embutido)


def texturas_ts(wad,ts=None):
    """Vínculo WAD↔TS das texturas (confirmado no GoW III v0x14 e no Ascension v0x15): cada textura traz um DDS cujo
    cabeçalho descreve a textura cheia, mas o payload só tem os mips menores; os mips maiores estão no .TS a partir de
    um u32 BE (offset 60 do payload; 0xFFFFFFFF/0xFFFFFFFE observados = não usa TS). vinculo_confirmado exige, para todas as texturas:
    trechos contíguos, sem sobreposição, cada trecho = bytes_cheios-bytes_embutidos, e soma = tamanho do .TS."""
    info=ler(wad);tipos=TIPO_TEXTURA[info['versao']];out=[];erros=[]
    with open(wad,'rb') as f:
        for e in info['entradas']:
            if e['tag']!=1 or e['tipo'] not in tipos or not e['nome'].lower().endswith('.dds'):continue  # v0x14 tipo 13 também traz SCR_/SCP_
            f.seek(e['offset']);raw=_read(f,e['tamanho'])
            try:t=_textura(raw)
            except ValueError as x:erros.append({'nome':e['nome'],'erro':str(x)});continue
            t.update(nome=e['nome'],registro_offset=e['cabecalho_offset']);out.append(t)
    total=None if ts is None else Path(ts).stat().st_size
    if ts is not None and Path(ts).stem.casefold()!=Path(wad).stem.casefold():raise ValueError('nomes-base divergentes')
    stream=sorted((t for t in out if t['ts_offset'] is not None),key=lambda t:t['ts_offset']);pos=0;ok=total is not None and not erros
    for t in stream:
        t['contiguo']=t['ts_offset']==pos and t['bytes_ts']>0 and t['faces']==1;ok=ok and t['contiguo'];pos=t['ts_offset']+max(t['bytes_ts'],0)
    for t in out:
        if t['ts_offset'] is None and t['bytes_ts']!=0:ok=False;t['inconsistente']=True
    return {'versao':info['versao'],'texturas':out,'erros':erros,'no_ts':len(stream),'bytes_ts_somados':pos,'ts_bytes':total,
            'consistente':bool(ok and pos==total),'vinculo_confirmado':bool(ok and pos==total and stream),'metodo':'tamanho cheio do DDS menos embutido; contiguidade e soma exata'}


def extrair_textura(wad,ts,nome,destino):
    """Grava um DDS completo (todos os mips, resolução original): cabeçalho + mips do TS + mips embutidos. Saída exclusiva."""
    r=texturas_ts(wad,ts)
    if not r['consistente']:raise ValueError('vínculo WAD↔TS não confirmado para este par')
    t=next((x for x in r['texturas'] if x['nome']==nome),None)
    if t is None:raise ValueError('textura ausente')
    with open(wad,'rb') as f:
        f.seek(t['registro_offset']);h=_read(f,64);size=struct.unpack_from('>I',h,4)[0];raw=_read(f,size)
    dds=raw[t['dds_offset']:]
    top=b''
    if t['ts_offset'] is not None:
        with open(ts,'rb') as g:g.seek(t['ts_offset']);top=_read(g,t['bytes_ts'])
    with open(destino,'xb') as o:o.write(dds[:128]+top+dds[128:])
    return dict(t,destino=str(destino),bytes=128+len(top)+len(dds)-128)
