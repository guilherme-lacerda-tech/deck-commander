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

def resumir(caminho):
    with open(caminho,'rb') as f:
        total=_total(f); count,_,start,end=struct.unpack('>IIII',_read(f,0,16,total))
        candidate=1<=count<=127 and start==0
        if candidate and not 16<=end<total//2048:
            raise ValueError("Região cifrada ou inválida")
        b=_read(f,16*2048,2048,total)
        if b[:7]!=b'\x01CD001\x01': raise ValueError("PVD inválido")
        volume=b[40:72].decode('ascii').rstrip(' \0')
        blocks=struct.unpack_from('<I',b,80)[0];mirror=struct.unpack_from('>I',b,84)[0]
        size=struct.unpack_from('<H',b,128)[0];msize=struct.unpack_from('>H',b,130)[0]
        if blocks!=mirror or size!=msize or size!=2048 or not 16<blocks<=total//size: raise ValueError("Dimensões inválidas")
        if volume=='PS3VOLUME' and not candidate: raise ValueError("Região clara não comprovada; possível ISO cifrada")
        return dict(volume=volume,blocos=blocks,bloco_bytes=size,bytes_declarados=blocks*size,ps3_candidato=volume=='PS3VOLUME')
