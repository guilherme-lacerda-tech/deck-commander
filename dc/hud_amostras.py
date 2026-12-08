import csv,math
from pathlib import Path

def ler(path):
    if Path(path).stat().st_size>32*1024*1024:raise ValueError('log grande')
    out=[];header=None
    with open(path,encoding='utf-8-sig',newline='') as f:
        for row in csv.reader(f):
            if header is None:
                if 'fps' in row and 'frametime' in row:header=row
                continue
            if len(row)!=len(header):continue
            d=dict(zip(header,row))
            try:
                fps=float(d['fps']);ft=float(d['frametime'])
                if not all(math.isfinite(v) and v>0 for v in (fps,ft)):continue
                r=dict(fps=fps,frametime=ft)
                for k in ('gpu_load','cpu_load'):
                    v=d.get(k,'');x=float(v) if v else None
                    if x is not None and (not math.isfinite(x) or not 0<=x<=100):raise ValueError('carga inválida')
                    r[k]=x
                v=d.get('elapsed_ns',d.get('elapsed',''));x=int(v) if v else None
                if x is not None and x<0:raise ValueError('tempo inválido')
                r['elapsed_ns']=x
            except (ValueError,KeyError,OverflowError):continue
            out.append(r)
    if header is None:raise ValueError('cabeçalho ausente')
    return out
