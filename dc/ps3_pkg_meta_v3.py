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

def tipo_conteudo(caminho,cab):
    count=cab['metadata_count']; start=cab['metadata_offset']
    if count==0: return None
    if not 1<=count<=1024 or start<96: raise ValueError("Metadados inválidos")
    with open(caminho,'rb') as f:
        end=min(cab['header_size'],cab['data_offset'],cab['total_size'],_total(f),start+1048576)
        pos=start; result=None
        for _ in range(count):
            ident,n=struct.unpack('>II',_read(f,pos,8,end));pos+=8
            if pos+n>end: raise ValueError("TLV truncado")
            if ident==2:
                if n!=4 or result is not None: raise ValueError("Tipo de conteúdo inválido")
                result=struct.unpack('>I',_read(f,pos,n,end))[0]
            pos+=n
        return result
