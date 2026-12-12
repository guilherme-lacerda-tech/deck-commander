from dc.r5900_decode import sequencia
BR=set('BEQ BNE J JAL JR JALR'.split())
def blocos(dados,base=0):
    seq=sequencia(dados,base)
    end=base+len(dados)
    if base%4 or end>2**32:raise ValueError('intervalo inválido')
    if not seq:return dict(funcoes=[],blocos=[])
    leaders={base}; funcs={base}; slots=set(); branches={}
    for i in seq:
        p=i['pc'];op=i['op'];a=i['alvo']
        if op not in BR:continue
        if p in slots or p+4>=end:raise ValueError('delay inválido')
        slots.add(p+4);branches[p]=i
        if a is not None and base<=a<end:
            leaders.add(a)
            if op=='JAL':funcs.add(a)
        if p+8<end:leaders.add(p+8)
    if slots&leaders:raise ValueError('alvo no delay')
    out=[];ls=sorted(leaders)+[end]
    for a,b in zip(ls,ls[1:]):
        i=branches.get(b-8)
        if i and b-8>=a:
            op=i['op'];p=i['pc'];t=i['alvo'];alvos=[t,p+8] if op in ('BEQ','BNE','JAL') else [t] if op=='J' else [];delay=p+4
        else:alvos=[b] if b<end else [];delay=None
        out.append(dict(inicio=a,fim=b,alvos=alvos,delay=delay))
    return dict(funcoes=sorted(funcs),blocos=out)
