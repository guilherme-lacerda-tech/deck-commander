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

def listar(caminho,base=0):
    if not isinstance(base,int) or base<0: raise ValueError("Base inválida")
    with open(caminho,'rb') as f:
        total=_total(f)
        magic,count,names_size,_=struct.unpack('<4sIII',_read(f,base,16,total))
        if magic not in (b'PFS0',b'HFS0') or count>100000: raise ValueError("Formato inválido")
        stride=24 if magic==b'PFS0' else 64
        n=count*stride
        if n+names_size>LIMIT: raise ValueError("Metadados excedem limite")
        records=_read(f,base+16,n,total)
        names=_read(f,base+16+n,names_size,total)
        data=base+16+n+names_size; out=[]; seen=set()
        for i in range(count):
            off,size,no,hs=struct.unpack_from('<QQII',records,i*stride)
            end=names.find(b'\0',no)
            if no>=len(names) or end<0 or data+off+size>total or (magic==b'HFS0' and hs>size):
                raise ValueError("Entrada inválida")
            name=_name(names[no:end].decode('utf-8'))
            if name in seen: raise ValueError("Nome duplicado")
            seen.add(name)
            out.append(dict(nome=name,offset=data+off,tamanho=size,cifrada=name.lower().endswith('.nca')))
        return out

def extrair(caminho,nome,destino,base=0):
    _name(nome)
    for e in listar(caminho,base):
        if e['nome']==nome:
            if e['cifrada']: raise ValueError("Conteúdo cifrado")
            return _copy(caminho,destino,e['offset'],e['tamanho'])
    raise ValueError("Arquivo ausente")
