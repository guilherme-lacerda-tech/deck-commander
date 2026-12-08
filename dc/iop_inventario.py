import os,hashlib
from pathlib import Path
def inventariar(pasta,hle):
    p=Path(pasta)
    if p.is_symlink() or not p.is_dir() or not isinstance(hle,dict) or any(not isinstance(k,str) or not isinstance(v,str) for k,v in hle.items()):raise ValueError('entrada inválida')
    hle={k.casefold():v for k,v in hle.items()};out=[];n=0
    for root,dirs,files in os.walk(p,followlinks=False):
        dirs[:]=sorted(d for d in dirs if not (Path(root)/d).is_symlink())
        for name in sorted(files):
            n+=1
            if n>10000:raise ValueError('limite de arquivos')
            f=Path(root)/name
            if f.suffix.casefold()!='.irx' or f.is_symlink() or not f.is_file():continue
            h=hashlib.sha256();size=0
            with f.open('rb') as s:
                head=s.read(4);h.update(head);size+=len(head)
                for chunk in iter(lambda:s.read(1024*1024),b''):h.update(chunk);size+=len(chunk)
            out.append(dict(caminho=f.relative_to(p).as_posix(),tamanho=size,sha256=h.hexdigest(),elf=head==b'\x7fELF',estrategia=hle.get(name.casefold(),'pendente')))
    return sorted(out,key=lambda x:x['caminho'])
