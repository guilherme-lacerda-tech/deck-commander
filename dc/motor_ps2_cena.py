"""Scene protocol; no filesystem or process actions."""
import re
from pathlib import PurePosixPath

BOT={'a':'cross','b':'circle','x':'square','y':'triangle','start':'start','back':'select','up':'up','down':'down','left':'left','right':'right','l1':'l1','r1':'r1','l2':'l2','r2':'r2'}

def relativo(s):
    if not isinstance(s,str) or not s or len(s)>512 or '\\' in s or ':' in s or any(not re.fullmatch(r'[A-Za-z0-9_. -]+',x) or x in ('.','..') for x in s.split('/')):raise ValueError('caminho relativo inválido')
    return s

def inteiro(n,lo,hi):
    if type(n)is not int or not lo<=n<=hi:raise ValueError('inteiro fora do intervalo')
    return n

def validar(c):
    if not isinstance(c,dict) or set(c)-{'cena','state','replay','frames','rtc','aquecimento','press','axis','frame_at','audio','trace_iop','trace_adma','expect'}:raise ValueError('cena inválida')
    name=c['cena'];
    if not isinstance(name,str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,64}',name):raise ValueError('nome de cena inválido')
    f=inteiro(c['frames'],1,216000); warm=inteiro(c.get('aquecimento',0),0,f-1)
    r=dict(cena=name,state=relativo(c['state']),replay=relativo(c['replay']),frames=f,rtc=inteiro(c['rtc'],1,4102444800),aquecimento=warm)
    r['press']=[]
    for p in c.get('press',[]):
        if not isinstance(p,dict) or set(p)!={'frame','buttons','duration'}:raise ValueError('press inválido')
        frame=inteiro(p['frame'],0,f-1); duration=inteiro(p['duration'],1,f-frame);buttons=p['buttons']
        if not isinstance(buttons,list) or not buttons or len(set(buttons))!=len(buttons) or any(x not in BOT for x in buttons):raise ValueError('botão desconhecido')
        r['press'].append(dict(frame=frame,buttons=list(buttons),duration=duration))
    # Tokens de axis são opacos: não inventamos a gramática ausente do export.
    # O runner só aceita esta opção se explicitamente revisada no host.
    a=c.get('axis',[])
    if not isinstance(a,list) or len(a)>1000 or any(not isinstance(x,str) or not re.fullmatch(r'[A-Za-z0-9_.:+,-]{1,96}',x) for x in a):raise ValueError('axis inválido')
    r['axis']=list(a);r['frame_at']=[inteiro(x,0,f-1) for x in c.get('frame_at',[])]
    if len(r['frame_at'])>60 or len(r['press'])>1000:raise ValueError('roteiro grande')
    for k in ('audio','trace_iop','trace_adma'):
        r[k]=c.get(k,False)
        if type(r[k])is not bool:raise ValueError('opção inválida')
    exp=c.get('expect',{}); allowed=set(BOT.values())|{'l3','r3'}
    if not isinstance(exp,dict) or set(exp)-{'buttons','sticks'}:raise ValueError('expect inválido')
    b=exp.get('buttons',[]); s=exp.get('sticks',[])
    if not isinstance(b,list) or any(x not in allowed for x in b) or not isinstance(s,list) or any(type(x)is not int or not 0<=x<4 for x in s):raise ValueError('expect inválido')
    r['expect']=dict(buttons=list(b),sticks=list(s));return r

def argv(c,*,axis_revisado=False):
    c=validar(c)
    if c['axis'] and axis_revisado is not True:raise ValueError('gramática --axis ainda não confirmada no build')
    a=['--frames',str(c['frames']),'--rtc',str(c['rtc']),'--load-state',c['state'],'--replay',c['replay']]
    for p in c['press']:a+=['--press',f"{p['frame']}:{'+'.join(p['buttons'])}:{p['duration']}"]
    for x in c['axis']:a+=['--axis',x]
    for x in c['frame_at']:a+=['--frame-at',str(x)]
    if c['trace_iop']:a+=['--trace-iop','--trace-iop-hle']
    return a

def repeticoes(c,prefixo):
    c=validar(c)
    if not isinstance(prefixo,str) or not re.fullmatch('[A-Za-z0-9_-]{1,60}',prefixo):raise ValueError('prefixo inválido')
    return [dict(run_id=f'{prefixo}-{i}',cena=c.copy()) for i in range(1,4)]
