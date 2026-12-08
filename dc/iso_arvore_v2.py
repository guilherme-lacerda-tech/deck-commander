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

def _name(name, component=False):
    if not isinstance(name,str) or any(c in name for c in ("\\", "\x00", ":")):
        raise ValueError("Nome inseguro")
    parts = name.split('/')
    if any(p in ('', '.', '..') for p in parts) or (component and len(parts)!=1):
        raise ValueError("Nome inseguro")
    return name

from dc.iso_raiz_v2 import pvd, registro

def localizar(path,nome):
    parts=_name(nome).split('/')
    if len(parts)>64: raise ValueError("Profundidade excedida")
    cur=pvd(path); visited=set(); budget=LIMIT; count=0
    with open(path,'rb') as f:
        total=_total(f)
        for part in parts:
            start=cur['lba']*2048; size=cur['tamanho']
            if not cur['diretorio'] or start in visited or size>budget: raise ValueError("Diretório inválido ou ciclo")
            visited.add(start); budget-=size; found=None; seen=set()
            for off in range(0,size,2048):
                b=_read(f,start+off,min(2048,size-off),total); pos=0
                while pos<len(b) and b[pos]:
                    n=b[pos]
                    if pos+n>len(b): raise ValueError("Registro cruza setor")
                    r=registro(b[pos:pos+n],total); pos+=n; count+=1
                    if count>100000: raise ValueError("Muitas entradas")
                    if r['nome'] in ('\x00','\x01'): continue
                    key=_name(r['nome'],True).casefold()
                    if key in seen: raise ValueError("Nome ambíguo")
                    seen.add(key)
                    if key==part.casefold(): found=r
            if found is None: raise ValueError("Caminho não encontrado")
            if found['diretorio'] and found['lba']*2048 in visited: raise ValueError("Ciclo")
            cur=found
    return cur
