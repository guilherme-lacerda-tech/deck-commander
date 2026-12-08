"""Read-only PS3 GoW WAD tag inventory. No payload extraction or repacking.
Layout: community description (ResHax topic 19156) and observed root tags.
0x14 support assumes same 64-byte header as 0x15; real corpus validation required.
"""
from pathlib import Path
import os, struct
from collections import defaultdict

TIPOS={22:'textura',88:'animacao',119:'material',131:'modelo'}
TAGS={0:'marcador',1:'arquivo',2:'grupo_inicio',3:'grupo_fim',7:'stream_info',20:'raiz_v14',21:'raiz_v15',22:'pop_heap'}

def _read(f,n):
    b=f.read(n)
    if len(b)!=n:raise ValueError('WAD truncado')
    return b

def ler(path,*,max_entradas=100_000,max_profundidade=128):
    if not 1<=max_entradas<=500_000 or not 1<=max_profundidade<=256:raise ValueError('limites inválidos')
    with open(path,'rb') as f:
        total=os.fstat(f.fileno()).st_size; pos=0; entries=[]; parents=[]; version=None; root=None
        groups=defaultdict(lambda:{'entradas':0,'bytes':0}); warnings=[]
        while pos<total:
            f.seek(pos)
            if total-pos<64:
                if total-pos<=15 and not any(_read(f,total-pos)):break
                raise ValueError('cabeçalho WAD truncado')
            if len(entries)>=max_entradas:raise ValueError('limite de entradas WAD')
            header=_read(f,64); tag,kind,declared=struct.unpack_from('>HHI',header)
            name_bytes=header[8:]; name=name_bytes.split(b'\0',1)[0].decode('utf-8','replace')
            if tag in (20,21):
                if version is not None or any(e['tag']!=0 for e in entries) or kind!=0 or not name.startswith('WAD_'):raise ValueError('raiz WAD inválida')
                version=tag;root=name
            elif version is None and tag!=0:raise ValueError('raiz WAD ausente')
            size=0 if tag==0 else declared; data_off=pos+64; end=data_off+size; next_off=(end+15)&~15
            if end>total or next_off>total:raise ValueError('entrada WAD fora do arquivo')
            # Padding must be null; no heuristics to skip to another marker.
            f.seek(end)
            if any(_read(f,next_off-end)):raise ValueError('padding WAD não nulo')
            if tag==3:
                if not parents:raise ValueError('fim de grupo sem início')
                parents.pop()
            if tag==2 and len(parents)>=max_profundidade:raise ValueError('profundidade WAD excedida')
            category=TIPOS.get(kind,'desconhecido') if kind else 'estrutura'
            if tag==7:category='stream_info'
            e={'tag':tag,'tag_nome':TAGS.get(tag,'desconhecida'),'tipo':kind,'categoria':category,'nome':name,'nome_hex':name_bytes.split(b'\0',1)[0].hex(),'cabecalho_offset':pos,'offset':data_off,'tamanho':size,'campo_tamanho':declared,'grupos':list(parents)}
            entries.append(e);group=groups[category];group['entradas']+=1;group['bytes']+=size
            if tag==2:parents.append(name)
            pos=next_off
        if version is None:raise ValueError('raiz WAD ausente')
        if parents:warnings.append('grupos sem fechamento: '+str(len(parents)))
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


def identificar_auxiliar(path):
    with open(path,'rb') as f:b=f.read(16)
    if b.startswith(b'\x00\x0b\x00\x0b\x00\x00\x00\x04DC_WAD_C'):kind='DCB'
    elif b.startswith(b'\x00\x22\x00\x58') and b[8:16]==b'ANM_igc_':kind='AS'
    elif b.startswith(b'PSAR\x00\x01\x00\x04zlib'):kind='PSARC'
    else:kind=None
    return {'tipo':kind,'cabecalho_hex':b.hex(),'identificacao':'assinatura observada, não parser completo','estrutura_confirmada':False}
