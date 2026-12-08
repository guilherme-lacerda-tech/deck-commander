import struct
from pathlib import Path
def resumir(caminho):
    p=Path(caminho)
    with p.open('rb') as f:b=f.read(68)
    if len(b)!=68 or b[:4]!=b'XVAG' or b[32:36]!=b'fmat':raise ValueError('XVAG inválido')
    e='>' if b[8]&1 else '<';o=struct.unpack_from(e+'I',b,4)[0];s,c,k,n,n2,factor,t,z=struct.unpack_from(e+'8I',b,36)
    if s<28 or not 40+s<=o<=p.stat().st_size or not 1<=c<=32 or not 1<=t<=384000 or not n:raise ValueError('fmat inválido')
    return dict(endian='big' if e=='>' else 'little',offset_dados=o,canais=c,codec=k,amostras=n,taxa=t,bytes_declarados=z)
