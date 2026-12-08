import math,struct
from dc.malha_vif import iter_unpacks

def posicoes(bloco,escala,faces):
    if not isinstance(bloco,bytes) or len(bloco)>16*1024*1024 or not isinstance(escala,(float,int)) or isinstance(escala,bool) or not math.isfinite(escala) or escala<=0:raise ValueError('bloco/escala inválido')
    v=[]
    try:
        for u in iter_unpacks(bloco):
            if u['width']!=16 or u['comps']!=4 or not u['signed']:continue
            p,n,s=u['data_pos'],u['num'],u['size']
            if p<0 or s!=n*8 or p+s>len(bloco):raise ValueError('unpack truncado')
            v.extend(tuple(x*escala for x in row[:3]) for row in struct.iter_unpack('<hhhh',bloco[p:p+s]))
    except struct.error as e:raise ValueError('VIF truncado') from e
    if any(not all(math.isfinite(x) for x in p) for p in v):raise ValueError('coordenada não finita')
    if not isinstance(faces,list):raise ValueError('faces inválidas')
    f=[]
    for t in faces:
        if not isinstance(t,(tuple,list)) or len(t)!=3 or any(type(i) is not int or not 0<=i<len(v) for i in t) or len(set(t))!=3:raise ValueError('face inválida')
        f.append(tuple(t))
    return dict(vertices=v,faces=f)
