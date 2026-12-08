def corpo(p):
    try:u=p['upper'];l=p['lower'];f=p['flags'];op=u['op'];d,s,t,m=(u[k] for k in ('fd','fs','ft','mask'))
    except (TypeError,KeyError):raise ValueError('par inválido') from None
    if any(f.get(k) for k in 'IMDT') or l['op']!='NOP' or op not in ('NOP','ADD','SUB','MUL') or any(type(x)is not int or not 0<=x<32 for x in (d,s,t)) or type(m)is not int or not 0<=m<16:raise ValueError('VU fora do subconjunto')
    if op=='NOP' or not d:return ''
    sym={'ADD':'+','SUB':'-','MUL':'*'}[op]
    def v(r,j):return f'vf[{r}][{j}]' if r else '1.0f' if j==3 else '0.0f'
    return '\n'.join(f'vf[{d}][{j}] = {v(s,j)} {sym} {v(t,j)};' for j in range(4) if m&(8>>j))
def emitir(pares):
    if not isinstance(pares,list) or len(pares)>2048:raise ValueError('pares inválidos')
    ends=[i for i,p in enumerate(pares) if p['flags'].get('E')]
    if ends and ends!=[len(pares)-2]:raise ValueError('E exige slot final')
    return 'void vu(float vf[32][4]) {\n'+'\n'.join(corpo(p) for p in pares)+'\n}\n'
