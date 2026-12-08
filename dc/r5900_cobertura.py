from collections import Counter
from dc import r5900_segmentos,r5900_decode,r5900_emitir_c
def cobertura(caminho):
    h=Counter()
    for s in r5900_segmentos.segmentos(caminho):h.update(i['op'] for i in r5900_decode.sequencia(s['dados'],s['base']))
    n=sum(h.values());t=sum(v for k,v in h.items() if k in r5900_emitir_c.SUP)
    return dict(total=n,traduziveis=t,percentual=100*t/n if n else 0,histograma=dict(h),nao_cobertos={k:v for k,v in h.items() if k not in r5900_emitir_c.SUP})
