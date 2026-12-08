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

import json

def resumir(caminho):
    with open(caminho,'rb') as f:
        total=_total(f); magic=_read(f,0,4,total); binsize=None
        if magic==b'glTF':
            _,version,length=struct.unpack('<4sII',_read(f,0,12,total))
            if version!=2 or length!=total: raise ValueError("GLB inválido")
            pos=12; raw=None; count=0
            while pos<total:
                n,kind=struct.unpack('<I4s',_read(f,pos,8,total));pos+=8;count+=1
                if n%4 or pos+n>total or count>100000: raise ValueError("Chunk inválido")
                if count==1:
                    if kind!=b'JSON': raise ValueError("JSON ausente")
                    raw=_read(f,pos,n,total)
                elif kind==b'BIN\0':
                    if count!=2: raise ValueError("BIN fora de posição")
                    binsize=n
                elif kind==b'JSON': raise ValueError("JSON duplicado")
                pos+=n
            if raw is None: raise ValueError("JSON ausente")
            fmt='glb'
        else:
            raw=_read(f,0,total,total);fmt='gltf'
    obj=json.loads(raw.decode('utf-8'))
    if not isinstance(obj,dict) or not isinstance(obj.get('asset'),dict) or obj['asset'].get('version')!='2.0': raise ValueError("glTF inválido")
    def arr(key):
        a=obj.get(key,[])
        if not isinstance(a,list) or len(a)>100000 or any(not isinstance(x,dict) for x in a): raise ValueError("Array inválido")
        return a
    buffers=[]; used=False
    for i,b in enumerate(arr('buffers')):
        n=b.get('byteLength')
        if type(n)!=int or n<0: raise ValueError("byteLength inválido")
        if 'uri' in b and not isinstance(b['uri'],str): raise ValueError("URI inválida")
        if 'uri' not in b and fmt=='glb':
            if i!=0 or binsize is None or not 0<=binsize-n<=3: raise ValueError("BIN incompatível")
            used=True
        buffers.append(n)
    if binsize is not None and not used: raise ValueError("BIN sem buffer")
    return dict(formato=fmt,malhas=len(arr('meshes')),materiais=len(arr('materials')),texturas=len(arr('textures')),buffers=buffers,bytes_buffers=sum(buffers))
