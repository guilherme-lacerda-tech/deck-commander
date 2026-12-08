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

from dc.iso_arvore_v2 import localizar
from dc.iso_cnf_v2 import ler_system_cnf

def extrair(path,nome,destino):
    r=localizar(path,nome)
    if r['diretorio']: raise ValueError("Diretório não extraível")
    return _copy(path,destino,r['lba']*2048,r['tamanho'])
