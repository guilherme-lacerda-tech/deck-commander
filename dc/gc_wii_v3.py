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

def _copy(path, dest, offset, size):
    created = False
    try:
        with open(path,'rb') as f:
            if offset < 0 or size < 0 or offset+size > _total(f):
                raise ValueError("Intervalo inválido")
            f.seek(offset)
            with open(dest,'xb') as out:
                created = True
                while size:
                    chunk = f.read(min(size, 1048576))
                    if not chunk:
                        raise ValueError("Arquivo truncado")
                    out.write(chunk)
                    size -= len(chunk)
    except BaseException:
        if created:
            Path(dest).unlink(missing_ok=True)
        raise
    return str(dest)

from dc.gc_fst_v3 import listar_gc
from dc.wii_part_v3 import listar_wii

def _kind(caminho):
    with open(caminho,'rb') as f: b=_read(f,0x18,8,_total(f))
    if b[:4]==bytes.fromhex('5d1c9ea3'): return 'wii'
    if b[4:]==bytes.fromhex('c2339f3d'): return 'gc'
    raise ValueError("Disco inválido")

def listar(caminho): return listar_wii(caminho) if _kind(caminho)=='wii' else listar_gc(caminho)

def extrair(caminho,nome,destino):
    _name(nome)
    if _kind(caminho)!='gc': raise ValueError("Partição Wii cifrada; extração indisponível")
    for e in listar_gc(caminho):
        if e['nome']==nome: return _copy(caminho,destino,e['offset'],e['tamanho'])
    raise ValueError("Arquivo ausente")
