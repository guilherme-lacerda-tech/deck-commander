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

from dc.stfs_cab_v3 import cabecalho
from dc.stfs_reg_v3 import registros

def listar(caminho):
    off=cabecalho(caminho)['offset_tabela']
    with open(caminho,'rb') as f: entries=registros(_read(f,off,4096,_total(f)))
    by_id={e['indice']:e for e in entries}; paths={}
    if len(by_id)!=len(entries): raise ValueError("Índice duplicado")
    def resolve(i,seen):
        if i in seen or len(seen)>=64 or i not in by_id: raise ValueError("Pai inválido ou ciclo")
        if i in paths: return paths[i]
        e=by_id[i]; name=_name(e['nome'],True); parent=e['pai']
        if parent!=65535:
            if parent not in by_id or not by_id[parent]['diretorio']: raise ValueError("Pai não é diretório")
            name=resolve(parent,seen|{i})+'/'+name
        if len(name.split('/'))>64: raise ValueError("Profundidade excedida")
        paths[i]=name; return name
    out=[]; names=set()
    for i,e in sorted(by_id.items()):
        name=resolve(i,set())
        if name in names: raise ValueError("Nome duplicado")
        names.add(name)
        out.append(dict(nome=name,diretorio=e['diretorio'],tamanho=e['tamanho'],bloco=e['bloco']))
    return out
