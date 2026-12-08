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

def _ler(path):
    with open(path,'rb') as f:
        total=_total(f)
        magic,ver,comp,end,stride,count,block,flags=struct.unpack('>4sI4sIIIII',_read(f,0,32,total))
        if magic!=b'PSAR' or ver!=0x10004 or comp not in (b'zlib',b'lzma') or flags & ~3 or stride!=30 or not 1<=count<=100000 or not 256<=block<=65536 or block&(block-1): raise ValueError("PSARC não suportado")
        records_end=32+count*stride; width=((block-1).bit_length()+7)//8
        if not records_end<=end<=min(total,LIMIT) or (end-records_end)%width: raise ValueError("TOC inválida")
        lengths=(end-records_end)//width
        if lengths>1000000: raise ValueError("Tabela excede limite")
        b=_read(f,32,end-32,total); table=b[count*stride:]; out=[]; referenced=0
        for i in range(count):
            _,start,s,o=struct.unpack_from('>16sI5s5s',b,i*stride)
            size=int.from_bytes(s,'big'); off=int.from_bytes(o,'big')
            n=(size+block-1)//block; referenced+=n
            if referenced>1000000 or start+n>lengths or not end<=off<=total: raise ValueError("Entrada fora de limites")
            pos=off; remain=size; blocks=[]
            for j in range(start,start+n):
                physical=int.from_bytes(table[j*width:(j+1)*width],'big') or block
                logical=min(block,remain)
                if physical>block or pos+physical>total: raise ValueError("Bloco fora de limites")
                blocks.append((pos,physical,logical));pos+=physical;remain-=logical
            out.append(dict(tamanho=size,offset=off,blocos=blocks))
        return dict(compressao=comp.decode('ascii'),bloco=block,entradas=out),flags


def ler(path): return _ler(path)[0]
def ler_com_flags(path): return _ler(path)
