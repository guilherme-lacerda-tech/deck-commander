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

from dc.psarc_toc_v2 import ler_com_flags
from dc.psarc_bloco_v2 import decodificar

def catalogar(path):
    toc,flags=ler_com_flags(path); entries=toc['entradas']; comp=toc['compressao']; manifest=entries[0]
    if manifest['tamanho']>8*1024*1024: raise ValueError("Manifesto excede limite")
    parts=[]
    with open(path,'rb') as f:
        total=_total(f)
        for offset,physical,logical in manifest['blocos']:
            parts.append(decodificar(_read(f,offset,physical,total),logical,comp))
    text=b''.join(parts).decode('utf-8'); names=text.split('\n')
    if names and names[-1]=='': names.pop()
    names=[n[:-1] if n.endswith('\r') else n for n in names]
    if flags & 2:
        names=[n.replace('\\','/') for n in names]
        names=[n[1:] if n.startswith('/') else n for n in names]
    names=[_name(n) for n in names]
    if len(names)!=len(entries)-1 or len(set(n.casefold() if flags & 1 else n for n in names))!=len(names): raise ValueError("Manifesto inconsistente")
    return [(dict(nome=_name(name),tamanho=e['tamanho'],offset=e['offset'],compressao=comp,suportado=comp=='zlib'),e) for name,e in zip(names,entries[1:])]

def listar(path): return [public for public,_ in catalogar(path)]
