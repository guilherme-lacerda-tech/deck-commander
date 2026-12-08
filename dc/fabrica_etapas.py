def planejar(etapas, ate, checkpoint):
    if not isinstance(etapas,list) or len(etapas)>100000 or not isinstance(checkpoint,dict): raise ValueError('plano inválido')
    estados={}; resultado=[]
    for e in etapas:
        if not isinstance(e,dict): raise ValueError('etapa inválida')
        k,d,f=(e.get(x) for x in ('id','depende','fingerprint'))
        if not isinstance(k,str) or not k or k in estados or not isinstance(d,list) or not isinstance(f,str) or any(not isinstance(x,str) or x not in estados for x in d): raise ValueError('ordem/dependência inválida')
        c=checkpoint.get(k,{})
        ok=isinstance(c,dict) and c.get('fingerprint')==f and c.get('verificado') is True and all(estados[x]=='reutilizar' for x in d)
        estados[k]='reutilizar' if ok else 'executar'
        resultado.append(dict(id=k,estado=estados[k]))
    if not isinstance(ate,str) or ate not in estados: raise ValueError('etapa desconhecida')
    return resultado[:next(i+1 for i,e in enumerate(resultado) if e['id']==ate)]
