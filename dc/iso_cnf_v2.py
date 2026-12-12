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
from dc.iso_arvore_v2 import localizar

def interpretar(data):
    if len(data)>65536: raise ValueError("SYSTEM.CNF excede limite")
    fields={}
    for line in data.decode('utf-8').splitlines():
        key,sep,val=line.partition('=')
        if sep: fields[key.strip().upper()]=val.strip()
    boot=fields.get('BOOT2',fields.get('BOOT'))
    m=re.fullmatch(r'([A-Z]{4})_([0-9]{3})\.([0-9]{2})(?:;[0-9]+)?',re.split(r'[/\\:]',boot)[-1],re.I) if boot is not None else None
    return dict(boot=boot,versao=fields.get('VER'),title_id=(m[1].upper()+'-'+m[2]+m[3]) if m else None)

def ler_system_cnf(path):
    r=localizar(path,'SYSTEM.CNF')
    if r['diretorio'] or r['tamanho']>65536: raise ValueError("SYSTEM.CNF inválido")
    with open(path,'rb') as f: return interpretar(_read(f,r['lba']*2048,r['tamanho'],_total(f)))
