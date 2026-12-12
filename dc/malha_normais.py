import math

def normais(malha):
    try:v=malha['vertices'];f=malha['faces']
    except (TypeError,KeyError):raise ValueError('malha inválida') from None
    if not isinstance(v,(list,tuple)) or not isinstance(f,(list,tuple)) or len(v)>100000 or len(f)>100000 or any(not isinstance(p,(list,tuple)) or len(p)!=3 or any(not isinstance(x,(int,float)) or isinstance(x,bool) or not math.isfinite(x) for x in p) for p in v):raise ValueError('malha inválida')
    n=[[0.,0.,0.] for _ in v]
    for t in f:
        if not isinstance(t,(list,tuple)) or len(t)!=3 or any(type(i) is not int or not 0<=i<len(v) for i in t):raise ValueError('face inválida')
        a,b,c=[v[i] for i in t];u=[b[i]-a[i] for i in range(3)];w=[c[i]-a[i] for i in range(3)];q=[u[1]*w[2]-u[2]*w[1],u[2]*w[0]-u[0]*w[2],u[0]*w[1]-u[1]*w[0]]
        for i in t:
            for j in range(3):n[i][j]+=q[j]
    out=[]
    for p in n:
        l=math.hypot(*p)
        if not math.isfinite(l):raise ValueError('normal não finita')
        out.append(tuple(x/l for x in p) if l else (0,0,0))
    return out
