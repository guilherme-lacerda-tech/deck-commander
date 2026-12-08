"""Clear-only package metadata; preserve M03-08 public return contract."""
import hashlib,os,struct
from pathlib import Path
from dc import ps4_pkg
from dc.sfo_resumo import resumir_bytes

def _read(f,row,cap):
    if row['cifrada']:raise ValueError('entrada cifrada')
    o,n=row['offset'],row['tamanho'];total=os.fstat(f.fileno()).st_size
    if type(o)is not int or type(n)is not int or not 0<n<=cap or o<0 or o+n>total:raise ValueError('intervalo inválido')
    f.seek(o);b=f.read(n)
    if len(b)!=n:raise ValueError('entrada truncada')
    return b

def _meta(caminho,icon=False):
    with open(caminho,'rb') as f:
        header=f.read(128)
        if len(header)!=128 or header[:4]!=b'\x7fCNT':raise ValueError('Header inválido')
        count=struct.unpack_from('>I',header,16)[0]; cid=header[64:100].decode('ascii').rstrip('\0')
        rows=ps4_pkg.listar(caminho)
        if len(rows)!=count:raise ValueError('contagem inválida')
        selected={};cipher=sum(bool(e['cifrada']) for e in rows)
        for e in rows:
            if not e['cifrada'] and e['nome'] in ('param.sfo','icon0.png'):
                if e['nome'] in selected:raise ValueError('entrada duplicada')
                selected[e['nome']]=e
        sfo=raw=png=None
        if 'param.sfo' in selected:
            raw=_read(f,selected['param.sfo'],65536);sfo=resumir_bytes(raw)
        if icon and 'icon0.png' in selected:
            png=_read(f,selected['icon0.png'],16*1024**2)
            if not png.startswith(b'\x89PNG\r\n\x1a\n'):raise ValueError('ícone PNG inválido')
        summary=dict(content_id=cid,entry_count=count,title_id=sfo['title_id'] if sfo else None,versao=sfo['versao'] if sfo else None,entradas_cifradas=cipher)
        return summary,sfo,raw,png

def resumir(caminho):return _meta(caminho)[0]

def metadados(caminho,destino=None):
    summary,sfo,raw,png=_meta(caminho,True); files={}
    if destino is not None:
        d=Path(destino).absolute()
        if any(p.is_symlink() or getattr(p,'is_junction',lambda:False)() for p in (d,*d.parents)) or not d.is_dir():raise ValueError('destino inválido')
    created=[]
    try:
        for name,data in [('param.sfo',raw),('icon0.png',png)]:
            if data is None:continue
            files[name]=dict(bytes=len(data),sha256=hashlib.sha256(data).hexdigest())
            if destino is not None:
                p=d/name
                with p.open('xb') as f:created.append(p);f.write(data)
    except BaseException:
        for p in created:p.unlink(missing_ok=True)
        raise
    return dict(resumo=summary,sfo=sfo,arquivos=files,extraidos=destino is not None,certificado=False)
