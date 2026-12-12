from dc import elf_segmentos
from pathlib import Path

def segmentos(caminho):
    h=elf_segmentos.resumir(caminho)
    if (h.get('bits'),h.get('endian'),h.get('machine'))!=(32,'little',8):raise ValueError('ELF incompatível')
    rs=[];total=0;intervalos=[]
    with Path(caminho).open('rb') as f:
        for s in h['segmentos']:
            if s.get('type',s.get('tipo',1))!=1 or not s['flags']&1:continue
            b,n,o=s['vaddr'],s['filesz'],s['offset']
            if any(type(x) is not int or x<0 for x in (b,n,o)) or b%4 or n%4 or b+n>2**32 or total+n>16*1024*1024 or any(b<y and x<b+n for x,y in intervalos):raise ValueError('segmento inválido')
            total+=n
            f.seek(o);d=f.read(n)
            if len(d)!=n:raise ValueError('segmento truncado')
            intervalos.append((b,b+n));rs.append(dict(base=b,dados=d))
    return rs
