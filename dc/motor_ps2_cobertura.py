import re
from pathlib import Path
from collections import Counter
LOAD=re.compile(r'^\[ps2xIOP\] \[IOP\] loaded IRX id=(\d+) entry=0x([\da-fA-F]+) base=0x([\da-fA-F]+) start=(\d+)\s*$')
NATIVE=re.compile(r'^\[ps2xIOP\] \[IOP\] native code for (.+?\.irx)\s*$',re.I)
PAD=re.compile(r'^\[gow-pad2\] read buttons=(?:0x)?([\da-fA-F]{1,4}) sticks=([^,]+),([^,]+),([^,]+),([^,]+)\s*$')
SND=re.compile(r'^\[gow-snd\] #(\d+) cmd=0x([\da-fA-F]+) tamano=0x([\da-fA-F]+) datos=0x([\da-fA-F]+) ra=0x([\da-fA-F]+)\s*$')
RET=re.compile(r'^\[gow-snd\]\s+-> v0=0x([\da-fA-F]+)\s*$')
BOTOES='select l3 r3 start up right down left l2 r2 l1 r1 triangle circle cross square'.split()
def analisar(linhas,*,irx_esperados=None):
    if isinstance(linhas,str):linhas=linhas.splitlines()
    if irx_esperados is not None and (not isinstance(irx_esperados,list) or any(not isinstance(x,str) or not x.lower().endswith('.irx') for x in irx_esperados)):raise ValueError('inventário inválido')
    load=[];native=set();pad=0;btn=Counter();sticks=[set() for _ in range(4)];snd=Counter();ret=Counter();pending=None;mal=0;orphans=0
    for n,s in enumerate(linhas):
        if n>=2000000:raise ValueError('log excede limite')
        if not isinstance(s,str) or len(s)>65536:raise ValueError('linha inválida')
        s=s.strip();m=LOAD.fullmatch(s)
        if m:load.append(dict(id=int(m[1]),entry=int(m[2],16),base=int(m[3],16),start=int(m[4])));continue
        m=NATIVE.fullmatch(s)
        if m:native.add(m[1].replace('\\','/').split('/')[-1].casefold());continue
        m=PAD.fullmatch(s)
        if m:
            try:
                b=int(m[1],16);v=[int(x.strip(),16 if x.strip().lower().startswith('0x') else 10) for x in m.groups()[1:]]
                if any(not 0<=x<=255 for x in v):raise ValueError('stick fora do intervalo')
            except ValueError:mal+=1;continue
            pad+=1;btn.update(k for i,k in enumerate(BOTOES) if not b&(1<<i))
            for i,x in enumerate(v):sticks[i].add(x)
            continue
        m=SND.fullmatch(s)
        if m:
            if pending is not None:orphans+=1
            pending=int(m[2],16);snd[pending]+=1;continue
        m=RET.fullmatch(s)
        if m:
            if pending is None:orphans+=1
            else:ret[pending]+=1;pending=None
            continue
        if s.startswith(('[ps2xIOP] [IOP] loaded IRX','[ps2xIOP] [IOP] native code for','[gow-pad2] read','[gow-snd]')):mal+=1
    if pending is not None:orphans+=1
    exp=None if irx_esperados is None else {x.replace('\\','/').split('/')[-1].casefold() for x in irx_esperados}
    pend=['teste_fisico_controles','teste_fisico_audio','correlacionar_ids_irx_com_nomes']
    if exp is None:pend.append('inventario_irx_esperados')
    if not pad:pend.append('instrumentacao_controle_ausente')
    if not snd:pend.append('instrumentacao_som_ausente')
    return dict(iop=dict(carregamentos=len(load),ids=sorted({x['id'] for x in load}),irx_carregados=load,nativos=sorted(native),esperados=sorted(exp) if exp is not None else None,faltam=sorted(exp-native) if exp is not None else None,cobertura_nomes=len(exp&native)/len(exp) if exp else None),controle=dict(leitura=pad,botoes=dict(btn),sticks=[dict(min=min(x),max=max(x),distintos=len(x)) if x else None for x in sticks]),som=dict(comandos={f'0x{k:x}':v for k,v in sorted(snd.items())},retornos_observados={f'0x{k:x}':v for k,v in sorted(ret.items())},eventos_sem_par=orphans),linhas_invalidas=mal,pendencias=pend,certificado=False)
def ler(caminho,**kw):
    p=Path(caminho)
    if p.stat().st_size>64*1024*1024:raise ValueError('log grande')
    with p.open(encoding='utf-8-sig',errors='replace') as f:return analisar(f,**kw)
