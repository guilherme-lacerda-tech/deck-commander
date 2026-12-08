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

def cabecalho(caminho):
    with open(caminho,'rb') as f:
        total=_total(f); b=_read(f,0,0x381,total)
        header=struct.unpack_from('>I',b,0x340)[0]; flags=b[0x37b]
        count=struct.unpack_from('<H',b,0x37c)[0]; first=int.from_bytes(b[0x37e:0x381],'little')
        if b[:4] not in (b'LIVE',b'CON ',b'PIRS') or b[0x379]!=0x24 or flags not in (0,1) or count!=1 or first>=170 or header<0x381:
            raise ValueError("STFS não suportado")
        offset=((header+4095)//4096+first+(1 if flags else 2))*4096
        if offset+4096>total: raise ValueError("Tabela truncada")
        return dict(offset_tabela=offset)
