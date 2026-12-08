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

import re

def registro(b,total):
    if len(b)<34 or len(b)!=b[0] or not b[32] or 33+b[32]>len(b) or b[25]&128:
        raise ValueError("Registro ISO inválido")
    lba=struct.unpack_from('<I',b,2)[0]; size=struct.unpack_from('<I',b,10)[0]
    if lba!=struct.unpack_from('>I',b,6)[0] or size!=struct.unpack_from('>I',b,14)[0]:
        raise ValueError("Endian inconsistente")
    if lba*2048+size>total: raise ValueError("Extent inválido")
    if b[1] or b[26] or b[27]: raise ValueError("Extent estendido ou intercalado não suportado")
    name=b[33:33+b[32]].decode('ascii')
    return dict(nome=re.sub(r';[0-9]+$','',name),lba=lba,tamanho=size,diretorio=bool(b[25]&2))

def pvd(path):
    with open(path,'rb') as f:
        total=_total(f)
        count,_,start,_=struct.unpack('>IIII',_read(f,0,16,total))
        if 1<=count<=127 and start==0: raise ValueError("ISO PS3: use leitor específico de regiões claras")
        for i in range(16,64):
            b=_read(f,i*2048,2048,total)
            if b[1:7]!=b'CD001\x01': raise ValueError("Descritor inválido")
            if b[0]==255: break
            if b[0]==1:
                if b[40:72].rstrip(b' \0')==b'PS3VOLUME': raise ValueError("ISO PS3 não suportada")
                root=registro(b[156:156+b[156]],total)
                if not root['diretorio'] or root['nome']!='\x00': raise ValueError("Raiz inválida")
                return root
    raise ValueError("PVD ausente")
