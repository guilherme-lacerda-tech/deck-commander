from copy import deepcopy
from dc.vu1_linear_c import corpo
def emitir(pares):
    if not isinstance(pares,list) or not pares or len(pares)>2048:raise ValueError('pares inválidos')
    n=len(pares);slots=set();controls={};bodies=[]
    for i,p in enumerate(pares):
        if p['pc']!=i*8:raise ValueError('pc inválido')
        lo=p['lower']['op'];e=p['flags'].get('E')
        if lo not in ('B','NOP') or (lo=='B' and e):raise ValueError('controle não suportado')
        if lo=='B' or e:
            if i+1>=n or i in slots:raise ValueError('delay inválido')
            slots.add(i+1);a=p['lower'].get('alvo')
            if lo=='B' and (type(a)is not int or a%8 or not 0<=a<8*n):raise ValueError('alvo inválido')
            controls[i]=a//8 if lo=='B' else None
        q=deepcopy(p);q['lower']['op']='NOP';bodies.append(corpo(q))
    if any(a in slots for a in controls.values() if a is not None):raise ValueError('alvo no delay')
    out=['int vu_branch(float vf[32][4],unsigned budget) {']
    for i,b in enumerate(bodies):
        out.extend([f'L{i}:','if (!budget) return -1;','--budget;',b])
        if i-1 in controls:
            a=controls[i-1];out.append('return 0;' if a is None else f'goto L{a};')
    return '\n'.join(out+['return 0;','}'])+'\n'
