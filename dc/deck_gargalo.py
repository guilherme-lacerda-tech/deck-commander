import math,statistics
def classificar(amostras,tempos):
    def num(x):return type(x) in (int,float) and math.isfinite(x) and x>=0
    if not isinstance(amostras,list) or len(amostras)<10 or not isinstance(tempos,dict):return 'indeterminado'
    try:f=[a['frametime'] for a in amostras];g=[a.get('gpu_load') for a in amostras];c,u,w=(tempos.get(k) for k in ('cpu_ms','gpu_ms','espera_ms'))
    except (TypeError,KeyError,AttributeError):return 'indeterminado'
    if not all(num(x) for x in f+[c,u,w]) or any(x<=0 for x in f):return 'indeterminado'
    t=statistics.median(f)
    if t<=16.667:return 'indeterminado'
    if w>=.5*t:return 'sincronizacao'
    if not all(num(x) and x<=100 for x in g):return 'indeterminado'
    g=statistics.median(g)
    if g>=90 and u>=c:return 'gpu'
    if g<85 and c>=u*1.2 and c>=.65*t:return 'cpu'
    return 'indeterminado'
