from pathlib import Path
import os
import struct

LIMIT = 32 * 1024 * 1024

def _read(f, offset, size, total):
    if offset < 0 or size < 0 or offset + size > total or size > LIMIT:
        raise ValueError("Intervalo inválido")
    f.seek(offset)
    data = f.read(size)
    if len(data) != size:
        raise ValueError("Arquivo truncado")
    return data

def _total(f):
    return os.fstat(f.fileno()).st_size

def info(caminho):
    with open(caminho,'rb') as f:
        total=_total(f); h=_read(f,0,12,total)
        if h[:4]==b'VAGp':
            h=_read(f,0,48,total)
            size,rate=struct.unpack_from('>II',h,12)
            if not rate or size%16 or 48+size>total: raise ValueError("VAG inválido")
            channels=1; samples=size//16*28; fmt='vag'
        elif h[:4]==b'RIFF' and h[8:]==b'WAVE':
            end=8+struct.unpack_from('<I',h,4)[0]
            if end<12 or end>total: raise ValueError("RIFF truncado")
            pos=12; fields=None; data=None; chunks=0
            while pos<end:
                tag,n=struct.unpack('<4sI',_read(f,pos,8,end)); pos+=8; chunks+=1
                if pos+n+(n&1)>end or chunks>100000: raise ValueError("Chunk inválido")
                if tag==b'fmt ':
                    if fields is not None or n<16: raise ValueError("fmt inválido")
                    fields=struct.unpack('<HHIIHH',_read(f,pos,16,end))
                elif tag==b'data':
                    if data is not None: raise ValueError("data duplicado")
                    data=n
                pos+=n+(n&1)
            if fields is None or data is None: raise ValueError("Chunks ausentes")
            kind,channels,rate,byte_rate,align,bits=fields
            if kind!=1 or not 1<=channels<=32 or not rate or bits not in (8,16,24,32) or align!=channels*bits//8 or byte_rate!=rate*align or data%align:
                raise ValueError("PCM inválido")
            samples=data//align; fmt='wav'
        else: raise ValueError("Formato não suportado")
        return dict(formato=fmt,canais=channels,taxa=rate,amostras=samples,duracao=samples/rate)
