from dc import funcao_hash as h

def comparar(a,b):
    if not isinstance(a,dict) or not isinstance(b,dict) or any(type(k) is not int or k<0 for k in list(a)+list(b)):raise ValueError('endereços inválidos')
    ex={};norm={}
    for k in sorted(a):
        ex.setdefault(h.exato(a[k]),[]).append(k);norm.setdefault(h.hash_bloco(a[k]),[]).append(k)
    r=[]
    for k in sorted(b):
        xs=ex.get(h.exato(b[k]),[]);ns=norm.get(h.hash_bloco(b[k]),[])
        r.append(dict(destino=k,origens=list(xs or ns),classe='exato' if xs else 'candidato' if ns else 'novo'))
    return r
