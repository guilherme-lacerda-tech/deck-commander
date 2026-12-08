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

def listar_gc(caminho):
    with open(caminho,'rb') as f:
        total=_total(f)
        if _read(f,0x1c,4,total)!=bytes.fromhex('c2339f3d'): raise ValueError("Magic GC inválido")
        off,size=struct.unpack('>II',_read(f,0x424,8,total)); b=_read(f,off,size,total)
    if len(b)<12: raise ValueError("FST truncada")
    root,parent,count=struct.unpack_from('>III',b)
    if root>>24!=1 or parent!=0 or not 1<=count<=100000 or count*12>len(b): raise ValueError("Raiz inválida")
    strings=b[count*12:]; stack=[(0,count,'')]; out=[]; seen=set()
    for i in range(1,count):
        while stack and stack[-1][1]==i: stack.pop()
        if not stack or len(stack)>64: raise ValueError("Árvore inválida")
        parent,end,prefix=stack[-1]; word,a,z=struct.unpack_from('>III',b,i*12)
        kind=word>>24; n=word&0xffffff; stop=strings.find(b'\0',n)
        if kind not in (0,1) or n>=len(strings) or stop<0: raise ValueError("Registro inválido")
        name=prefix+_name(strings[n:stop].decode('utf-8'),True)
        if name in seen: raise ValueError("Nome duplicado")
        seen.add(name)
        if kind==1:
            if a!=parent or not i<z<=end: raise ValueError("Pai ou fim inválido")
            stack.append((i,z,name+'/'))
        else:
            if a+z>total: raise ValueError("Arquivo truncado")
            out.append(dict(nome=name,offset=a,tamanho=z))
    return out
