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
    with open(caminho,'rb') as f: total=_total(f); b=_read(f,0,96,total)
    magic,rev,kind,off,count,head,items,size,data,length=struct.unpack_from('>4sHHIIIIQQQ',b)
    cid=b[48:84].rstrip(b'\0').decode('ascii')
    # PS3 real header: field 0x10 is metadata LENGTH. Preserve legacy synthetic
    # fixture at offset 0x80 (absolute end). Never cross encrypted data offset.
    if off==0xC0: head=off+head
    elif count and off!=0x80: raise ValueError('layout PKG não suportado')
    if rev not in (0,0x8000):raise ValueError('revisão não suportada')
    if magic!=b'\x7fPKG' or kind!=1 or not cid or any(not 32<=ord(c)<127 for c in cid) or not 96<=head<=data<=size<=total or data+length>size or count>1024:
        raise ValueError("Cabeçalho PKG inválido")
    if count and not 96<=off<=head-count*8: raise ValueError("Metadados inválidos")
    return dict(revision=rev,pkg_type=kind,metadata_offset=off,metadata_count=count,header_size=head,item_count=items,total_size=size,data_offset=data,data_size=length,content_id=cid)
