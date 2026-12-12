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

def nomes(fnt,fat_count):
    if not 8<=len(fnt)<=LIMIT or not 0<=fat_count<=100000: raise ValueError("FNT inválida")
    count=struct.unpack_from('<H',fnt,6)[0]
    if not 1<=count<=4096 or count*8>len(fnt): raise ValueError("Número de diretórios inválido")
    dirs=[struct.unpack_from('<IHH',fnt,i*8) for i in range(count)]
    offsets=sorted(d[0] for d in dirs)
    if offsets[0]<count*8 or offsets[-1]>=len(fnt) or len(set(offsets))!=count: raise ValueError("Subtabelas inválidas")
    ends=dict(zip(offsets,offsets[1:]+[len(fnt)])); visited=set(); names=set(); ids=set(); out=[]
    def visit(i,prefix,depth):
        if i in visited or not 0<=i<count or depth>64: raise ValueError("Diretório inválido")
        visited.add(i); pos,fid,_=dirs[i]; end=ends[pos]
        while pos<end:
            flag=fnt[pos];pos+=1
            if flag==0:return
            n=flag&127
            if not n or pos+n>end: raise ValueError("Nome truncado")
            name=prefix+_name(fnt[pos:pos+n].decode('utf-8'),True);pos+=n
            if name in names: raise ValueError("Nome duplicado")
            names.add(name)
            if flag&128:
                if pos+2>end: raise ValueError("ID truncado")
                child=struct.unpack_from('<H',fnt,pos)[0]-0xf000;pos+=2
                if not 0<=child<count or dirs[child][2]!=0xf000+i: raise ValueError("Pai inválido")
                visit(child,name+'/',depth+1)
            else:
                if not 0<=fid<fat_count or fid in ids: raise ValueError("ID inválido")
                ids.add(fid);out.append(dict(nome=name,id=fid));fid+=1
        raise ValueError("Subtabela sem terminador")
    visit(0,'',0)
    if len(visited)!=count: raise ValueError("Diretórios órfãos")
    return out
