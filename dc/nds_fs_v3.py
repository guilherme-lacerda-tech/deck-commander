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

from dc.nds_tabelas_v3 import tabelas
from dc.nds_nomes_v3 import nomes

def listar(caminho):
    t=tabelas(caminho); fat=t['fat']; out=[]
    for e in nomes(t['fnt'],len(fat)):
        a,b=fat[e['id']];out.append(dict(nome=e['nome'],offset=a,tamanho=b-a))
    return out

def extrair(caminho,nome,destino):
    _name(nome)
    for e in listar(caminho):
        if e['nome']==nome: return _copy(caminho,destino,e['offset'],e['tamanho'])
    raise ValueError("Arquivo ausente")
