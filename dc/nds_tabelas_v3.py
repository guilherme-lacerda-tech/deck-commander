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

def tabelas(caminho):
    with open(caminho,'rb') as f:
        total=_total(f); fo,fs,ao,az=struct.unpack('<IIII',_read(f,0x40,16,total))
        if fs<8 or az%8 or az//8>100000 or fs+az>LIMIT: raise ValueError("Tabelas inválidas")
        fnt=_read(f,fo,fs,total); fat=list(struct.iter_unpack('<II',_read(f,ao,az,total)))
        if any(a>b or b>total for a,b in fat): raise ValueError("FAT inválida")
        return dict(fnt=fnt,fat=fat)
