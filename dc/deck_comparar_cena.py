import math
def comparar(a,b):
    try:
        for k in ('cena','hardware','config_base'):
            if not a[k] or a[k]!=b[k]:raise ValueError('identidade divergente')
        k=('media','low1','p99_ms');x=[a['stats'][i] for i in k];y=[b['stats'][i] for i in k]
        if any(type(i) not in (int,float) or not math.isfinite(i) or i<=0 for i in x+y):raise ValueError('stats inválidas')
    except (TypeError,KeyError):raise ValueError('dados inválidos') from None
    d=[j-i for i,j in zip(x,y)]
    return dict(delta_media=d[0],delta_low1=d[1],delta_p99_ms=d[2],regressao=y[0]<.98*x[0] or y[1]<.98*x[1] or y[2]>1.02*x[2])
