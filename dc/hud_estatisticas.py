import math,statistics

def calcular(amostras):
    if not amostras:raise ValueError('amostras vazias')
    try:f=sorted(a['fps'] for a in amostras);t=sorted(a['frametime'] for a in amostras)
    except (TypeError,KeyError):raise ValueError('amostra inválida') from None
    if not all(isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x) and x>0 for x in f+t):raise ValueError('amostra inválida')
    n=len(f);m=statistics.median(t)
    return dict(n=n,media=statistics.mean(f),low1=statistics.mean(f[:math.ceil(n*.01)]),low01=statistics.mean(f[:math.ceil(n*.001)]),p99_ms=t[math.ceil(.99*n)-1],stutters=sum(x>2*m for x in t))
