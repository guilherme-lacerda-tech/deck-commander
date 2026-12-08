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

from dc.psarc_nomes_v2 import catalogar, listar
from dc.psarc_toc_v2 import ler_com_flags
from dc.psarc_bloco_v2 import decodificar

def extrair(path,nome,destino):
    _,flags=ler_com_flags(path)
    _name(nome)
    for public,e in catalogar(path):
        if (public['nome'].casefold() if flags&1 else public['nome'])!=(nome.casefold() if flags&1 else nome): continue
        if not public['suportado']: raise ValueError("Compressão não suportada")
        created=False
        try:
            with open(path,'rb') as f:
                total=_total(f)
                with open(destino,'xb') as out:
                    created=True
                    for off,size,logical in e['blocos']:
                        out.write(decodificar(_read(f,off,size,total),logical,public['compressao']))
        except BaseException:
            if created: Path(destino).unlink(missing_ok=True)
            raise
        return str(destino)
    raise ValueError("Arquivo ausente")
