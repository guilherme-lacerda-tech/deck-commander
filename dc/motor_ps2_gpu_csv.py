import csv,math,statistics
from datetime import datetime
from pathlib import Path
from dc import hud_estatisticas

def ler(caminho):
    p=Path(caminho)
    if p.stat().st_size>32*1024*1024:raise ValueError('CSV grande')
    out=[];bad=0
    def numero(s,unit):
        s=s.strip()
        if s.casefold() in ('[unknown error]','[not supported]','n/a','[n/a]',''):return None
        if s.endswith(unit):s=s[:-len(unit)].strip()
        n=float(s)
        if not math.isfinite(n) or n<0:raise ValueError('número inválido')
        return n
    with p.open(encoding='utf-8-sig',newline='') as f:
        for r in csv.reader(f):
            if not r or not any(x.strip() for x in r):continue
            try:
                if len(r)!=5:raise ValueError('colunas')
                ts=datetime.strptime(r[0].strip(),'%Y/%m/%d %H:%M:%S.%f').isoformat(timespec='milliseconds')
                u,mem,clk,temp=[numero(s,k) for s,k in zip(r[1:],('%','MiB','MHz','C'))]
                if u is not None and u>100:raise ValueError('utilização inválida')
                out.append(dict(timestamp=ts,gpu_load=u,mem_mib=mem,clock_mhz=clk,temp_c=temp))
            except (ValueError,OverflowError):bad+=1
    return dict(amostras=out,linhas_invalidas=bad)
def resumir(amostras):
    out={}
    for k in ('gpu_load','mem_mib','clock_mhz','temp_c'):
        v=[a[k] for a in amostras if a[k] is not None]
        if any(type(x) not in (int,float) or not math.isfinite(x) or x<0 or k=='gpu_load' and x>100 for x in v):raise ValueError('amostra inválida')
        out[k]=dict(n=len(v),ausentes=len(amostras)-len(v),media=statistics.mean(v) if v else None,mediana=statistics.median(v) if v else None,maximo=max(v) if v else None)
    return out
def combinar(amostras_hud,amostras_gpu):
    return dict(hud=hud_estatisticas.calcular(amostras_hud),gpu=resumir(amostras_gpu),alinhamento_temporal=False,fonte_gpu='nvidia-smi PC; não prova desempenho do Deck')
