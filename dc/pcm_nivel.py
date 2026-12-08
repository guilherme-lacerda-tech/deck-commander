import math
def medir(amostras):
    if not isinstance(amostras,list) or not 0<len(amostras)<=2000000 or any(type(x)is not int or not -32768<=x<=32767 for x in amostras):raise ValueError('PCM16 inválido')
    rms=math.sqrt(sum(x*x for x in amostras)/len(amostras));p=max(map(abs,amostras))
    def db(v):return 20*math.log10(v/32768) if v else None
    return dict(rms=rms,pico=p,dbfs_rms=db(rms),dbfs_pico=db(p))
def normalizar(amostras,alvo_dbfs=-18,pico_max=32767):
    r=medir(amostras)
    if not isinstance(alvo_dbfs,(int,float)) or not math.isfinite(alvo_dbfs) or not -1000<=alvo_dbfs<=100 or type(pico_max)is not int or not 0<=pico_max<=32767:raise ValueError('alvo inválido')
    if not r['pico']:return list(amostras)
    g=min(32768*10**(alvo_dbfs/20)/r['rms'],pico_max/r['pico'])
    return [max(-32768,min(32767,round(x*g))) for x in amostras]
