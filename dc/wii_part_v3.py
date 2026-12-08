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

def listar_wii(caminho):
    with open(caminho,'rb') as f:
        total=_total(f)
        if _read(f,0x18,4,total)!=bytes.fromhex('5d1c9ea3'): raise ValueError("Magic Wii inválido")
        groups=_read(f,0x40000,32,total); out=[]; seen=set()
        for count,word in struct.iter_unpack('>II',groups):
            if not count: continue
            if count+len(out)>100000: raise ValueError("Muitas partições")
            table=_read(f,word*4,count*8,total)
            for offset,kind in struct.iter_unpack('>II',table):
                offset*=4
                if not 0<offset<total or offset in seen: raise ValueError("Partição inválida")
                seen.add(offset);out.append(dict(offset=offset,tipo=kind,cifrada=True))
        return out
