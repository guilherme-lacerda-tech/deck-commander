def planejar(matches,origem,destino):
    if not isinstance(matches,list) or not isinstance(origem,dict) or not isinstance(destino,dict):raise ValueError('entrada inválida')
    e=[];c=[]
    for m in matches:
        if not isinstance(m,dict) or type(m.get('destino'))is not int or not isinstance(m.get('origens'),list) or m.get('classe') not in ('exato','candidato','novo'):raise ValueError('match inválido')
        if m['origens']:
            (e if m['classe']=='exato' and len(m['origens'])==1 else c).append(m['destino'])
    def same(k):return isinstance(origem.get(k),str) and bool(origem[k].strip()) and origem[k]==destino.get(k)
    return dict(funcoes_exatas=e,candidatos=c,gs_candidato=same('gs'),texturas_candidatas=same('texturas'))
