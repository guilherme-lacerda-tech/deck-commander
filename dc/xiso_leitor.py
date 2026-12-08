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

def listar(caminho, base=0):
    if not isinstance(base,int) or base < 0:
        raise ValueError("Base inválida")
    with open(caminho,'rb') as f:
        total = _total(f)
        header = _read(f,base+65536,2048,total)
        magic = b'MICROSOFT*XBOX*MEDIA'
        if header[:20]!=magic or header[-20:]!=magic:
            raise ValueError("XDVDFS inválido")
        sector,size = struct.unpack_from('<II',header,20)
        seen_tables=set(); result=[]; paths=set(); entries=0; budget=LIMIT
        def table(sec, size, prefix, depth):
            nonlocal entries,budget
            if depth>64 or sec in seen_tables or size>budget:
                raise ValueError("Ciclo ou limite de diretórios")
            seen_tables.add(sec); budget-=size
            b=_read(f,base+sec*2048,size,total)
            if not size: return
            seen=set()
            def visit(pos, level):
                nonlocal entries
                if depth+level>64 or pos in seen or pos+14>len(b):
                    raise ValueError("Registro inválido ou ciclo")
                seen.add(pos); entries+=1
                if entries>100000: raise ValueError("Muitas entradas")
                left,right,sect,length,attr,n=struct.unpack_from('<HHIIBB',b,pos)
                if not n or pos+14+n>len(b): raise ValueError("Nome truncado")
                name=_name(b[pos+14:pos+14+n].decode('ascii'),True)
                full=prefix+name
                if left: visit(left*4,level+1)
                if full in paths: raise ValueError("Nome duplicado")
                paths.add(full)
                off=base+sect*2048
                if off+length>total: raise ValueError("Extent inválido")
                if attr&16: table(sect,length,full+'/',depth+level+1)
                else: result.append(dict(nome=full,offset=off,tamanho=length))
                if right: visit(right*4,level+1)
            visit(0,0)
        table(sector,size,'',0)
        return result

def extrair(caminho,nome,destino,base=0):
    _name(nome)
    for e in listar(caminho,base):
        if e['nome']==nome: return _copy(caminho,destino,e['offset'],e['tamanho'])
    raise ValueError("Arquivo ausente")
