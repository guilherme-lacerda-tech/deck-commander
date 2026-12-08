from __future__ import annotations
from pathlib import Path
import os
import hashlib
import argparse
import json
from collections import Counter,defaultdict
import dc.receitas_formato as rf

_FORMATOS={'png_ihdr','dds','ktx2','pvr3'}

def catalogar(pasta):
    root=Path(pasta)
    if not root.is_dir(): raise ValueError("Pasta inexistente")
    items=[]; ignored=0; groups=defaultdict(list); counts=Counter()
    def pot(x): return isinstance(x,int) and x>0 and x&(x-1)==0
    for base,dirs,files in os.walk(root,followlinks=False):
        dirs[:]=sorted(d for d in dirs if not (Path(base)/d).is_symlink())
        for filename in sorted(files):
            p=Path(base)/filename
            if p.is_symlink() or not p.is_file(): ignored+=1; continue
            match=next((r for r in rf.identificar(p) if r['id'] in _FORMATOS),None)
            if match is None: ignored+=1; continue
            fmt=match['id'];fields=match['campos'];w=fields.get('width',fields.get('pixel_width'));h=fields.get('height',fields.get('pixel_height'))
            sha=hashlib.sha1(); size=0
            with p.open('rb') as f:
                for chunk in iter(lambda:f.read(1048576),b''):
                    sha.update(chunk);size+=len(chunk)
            path=p.relative_to(root).as_posix(); digest=sha.hexdigest();groups[digest].append(path);counts[fmt]+=1
            items.append(dict(caminho=path,formato=fmt,largura=w,altura=h,maior_lado=max(w,h) if isinstance(w,int) and isinstance(h,int) else None,potencia_de_2=pot(w) and pot(h),bytes=size,sha1=digest))
    items.sort(key=lambda e:e['caminho']); duplicates=sorted((sorted(g) for g in groups.values() if len(g)>1),key=lambda g:g[0])
    return dict(pasta=str(root),itens=items,duplicados=duplicates,resumo=dict(por_formato=dict(sorted(counts.items())),ignorados=ignored,unicos=len(groups),bytes=sum(e['bytes'] for e in items)))

def main(argv=None):
    p=argparse.ArgumentParser();p.add_argument('pasta');args=p.parse_args(argv)
    print(json.dumps(catalogar(args.pasta),ensure_ascii=False,indent=1));return 0

if __name__=='__main__': raise SystemExit(main())
