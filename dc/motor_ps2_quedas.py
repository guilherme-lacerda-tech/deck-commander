"""O log registra uso das threads, não utilização de hardware GPU."""
from datetime import datetime
from pathlib import Path
import math
from collections import Counter
from dc import deck_gargalo,deck_ajustes
NUM='dur lentos pior perdido gpu vu1 emu setores setor vu_novos tex_hd pipelines'.split()
INT=set('lentos setores setor vu_novos tex_hd pipelines'.split())
def linha(s):
    if not isinstance(s,str) or len(s)>16384:raise ValueError('linha inválida')
    parts=s.strip().split(';');ts=parts[0].strip()
    try:datetime.strptime(ts,'%Y-%m-%d %H:%M:%S')
    except ValueError:raise ValueError('data inválida') from None
    out={'timestamp':ts}
    for v in parts[1:]:
        k,sep,x=v.strip().partition('=');k=k.strip();x=x.strip()
        if not sep or k in out or k not in NUM+['video']:raise ValueError('campo inválido')
        if k=='video':out[k]=x;continue
        try:val=int(x) if k in INT else float(x)
        except ValueError:raise ValueError('número inválido') from None
        if not math.isfinite(val) or val<0:raise ValueError('número inválido')
        out[k]=val
    if not all(k in out for k in NUM+['video']):raise ValueError('campos ausentes')
    return out
def classificar(t,*,amostras=None,tempos=None):
    c=[]
    if t['pipelines']>0:c.append('compilacao_pipeline')
    if t['vu_novos']>0:c.append('vu_novo')
    if t['setores']>0:c.append('disco_streaming')
    if t['tex_hd']>0:c.append('carga_hd')
    if t['video'].strip().casefold() not in ('','0','-','none','off','nao','não','false','inativo','nenhum'):c.append('video')
    g=deck_gargalo.classificar(amostras or [],tempos or {})
    if g=='gpu':c.append('gargalo_gpu')
    if t['vu1']>=90:c.append('thread_vu1')
    if t['emu']>=90:c.append('thread_ee')
    if t['gpu']>=90 and g!='gpu':c.append('thread_gpu_apresentacao')
    if not c:c=['indeterminado']
    return dict(causa_principal=c[0],causas=c,gargalo=g,hipotese=True)
def ler(caminho):
    p=Path(caminho)
    if p.stat().st_size>32*1024*1024:raise ValueError('log grande')
    out=[];invalidas=0
    with p.open(encoding='utf-8-sig',errors='replace') as f:
        for s in f:
            if not s.strip():continue
            try:out.append(linha(s))
            except ValueError:invalidas+=1
    return dict(trechos=out,linhas_invalidas=invalidas)
def agregar(trechos,*,cenas=None,medicoes=None,plataforma='PS2',codigo_otimizado=False):
    # cenas: timestamp exato -> nome explicitamente anotado; sem inventar cenas.
    cenas={} if cenas is None else cenas;medicoes={} if medicoes is None else medicoes;out={};det=[]
    if not isinstance(cenas,dict) or not isinstance(medicoes,dict) or any(not isinstance(v,str) or not v.strip() for v in cenas.values()):raise ValueError('anotações inválidas')
    for t in trechos:
        m=medicoes.get(t['timestamp'],{});r=classificar(t,amostras=m.get('amostras'),tempos=m.get('tempos'));nome=cenas.get(t['timestamp'],'sem_cena_anotada')
        gate=m.get('gate','inconclusivo');g=r['gargalo']
        a=deck_ajustes.recomendar(plataforma,g,gate,codigo_otimizado)
        if not codigo_otimizado and any(x.startswith('reduzir_') for x in a):a=['otimizar_codigo']
        det.append(dict(trecho=dict(t),cena=nome,ajustes=a,**r));d=out.setdefault(nome,dict(trechos=0,lentos=0,perdido_ms=0.0,pior_ms=0.0,causas=Counter()))
        d['trechos']+=1;d['lentos']+=t['lentos'];d['perdido_ms']+=t['perdido'];d['pior_ms']=max(d['pior_ms'],t['pior']);d['causas'].update(r['causas'])
    for d in out.values():d['causas']=dict(d['causas'])
    return dict(cenas=out,trechos=det)
