"""Local, read-only inventory of explicitly selected game folders/files.
Stable snapshots are not proof of download completion. No game execution.
"""
import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path
import stat
import time
import re

ALIASES={'bloodborne':('bloodborne',),'re4_remake':('residentevil4remake','re4remake'),'miles_morales':('milesmorales',),'gow_ascension':('godofwarascension','gowascension'),'gow3':('godofwariii','godofwar3','gow3'),'mgs4':('metalgearsolid4','mgs4')}
EXT={'.iso','.pkg','.psarc','.sfo'}
INCOMPLETE={'.part','.partial','.crdownload','.download','.tmp','.aria2','.torrent','.!qb','.bc!'}
MAX_ENTRIES=100_000
MAX_META=64
MIN_INTERVAL=60

def normalize(s):return re.sub('[^a-z0-9]','',s.casefold())
def unsafe(p):return any(q.is_symlink() or getattr(q,'is_junction',lambda:False)() for q in (p,*p.parents))
def choose(root):
    root=Path(root).absolute()
    if unsafe(root) or not root.is_dir():raise ValueError('raiz inválida')
    out={j:[] for j in ALIASES}
    with os.scandir(root) as it:
        for i,e in enumerate(it):
            if i>=MAX_ENTRIES:raise ValueError('raiz excede limite')
            if e.is_symlink() or not(e.is_dir(follow_symlinks=False) or e.is_file(follow_symlinks=False)):continue
            p=Path(e.path)
            if unsafe(p):continue
            n=normalize(e.name)
            for j,names in ALIASES.items():
                if any(a in n for a in names) and not(j=='gow3' and 'ascension' in n):out[j].append(str(p))
    return {j:sorted(v) for j,v in out.items()}

def snapshot(path):
    p=Path(path).absolute()
    if unsafe(p) or not p.exists():raise ValueError('origem ausente/insegura')
    h=hashlib.sha256();count=0;total=0;incomplete=0;metadata=[];stack=[p]
    while stack:
        q=stack.pop();count+=1
        if count>MAX_ENTRIES:raise ValueError('limite da árvore')
        if unsafe(q):raise ValueError('link/junction na árvore')
        s=q.lstat();rel='.' if q==p else q.relative_to(p).as_posix()
        if stat.S_ISDIR(s.st_mode):
            with os.scandir(q) as it:
                children=[]
                for e in it:
                    if len(children)+count+len(stack)>=MAX_ENTRIES:raise ValueError('limite da árvore')
                    children.append(Path(e.path))
            stack.extend(sorted(children,key=lambda x:x.name,reverse=True));kind='dir'
        elif stat.S_ISREG(s.st_mode):
            kind='file';total+=s.st_size
            if q.suffix.casefold() in INCOMPLETE or q.name.casefold().endswith('.!qb'):incomplete+=1
            if q.suffix.casefold() in EXT:
                if len(metadata)<MAX_META:metadata.append({'rel':rel,'size':s.st_size,'mtime_ns':s.st_mtime_ns,'suffix':q.suffix.casefold()})
                else:raise ValueError('mais de 64 metadados; dividir origem explicitamente')
        else:raise ValueError('arquivo especial')
        h.update(json.dumps([rel,kind,s.st_size,s.st_mtime_ns],ensure_ascii=True,separators=(',',':')).encode()+b'\n')
    return {'path':str(p),'fingerprint':h.hexdigest(),'entries':count,'bytes':total,'incomplete_markers':incomplete,'metadata':metadata}

def scan(root,overrides=None,*,clock=time.time):
    selected=choose(root)
    for j,v in (overrides or {}).items():
        if j not in ALIASES:raise ValueError('jogo inválido')
        selected[j]=list(v)
    items={}
    for j,paths in selected.items():
        records=[]
        for p in paths:
            try:records.append(snapshot(p))
            except (OSError,ValueError) as e:records.append({'path':p,'erro':str(e)[:300]})
        items[j]=records
    return {'version':1,'timestamp':clock(),'jogos':items}

def analyze(p,suffix,j,*,importer=importlib.import_module):
    # All readers are already published by previous rounds or explicitly pending.
    # No extraction, no decryption; PS3 discs use region-aware reader only.
    if suffix=='.iso' and j in ('gow_ascension','gow3','mgs4'):
        m=importer('dc.ps3_disco').info(p)
        return {k:m.get(k) for k in ('volume','blocos','bloco_bytes','param_sfo','title_id')} | {'regioes':len(m.get('regioes',[]))}
    if suffix=='.pkg':
        if j in ('bloodborne','re4_remake','miles_morales'):
            m=importer('dc.ps4_pkg_resumo').resumir(p)
            return {k:m.get(k) for k in ('content_id','entry_count','title_id','versao','entradas_cifradas')}
        m=importer('dc.ps3_pkg_v3').listar(p)
        return {k:m.get(k) for k in ('content_id','item_count','content_type','categoria','cifrada')}
    if suffix=='.sfo':
        m=importer('dc.sfo_resumo').resumir(p)
        return {k:m.get(k) for k in ('title_id','titulo','versao','categoria')}
    if suffix=='.psarc' and j in ('gow_ascension','gow3','mgs4'):
        # Header/TOC only: never inflate content, no listing all names.
        mod=importer('dc.psarc_toc_v2')
        if hasattr(mod,'ler_com_flags'):m,fl=mod.ler_com_flags(p)
        else:m,fl=mod.ler(p),0
        return {'compressao':m['compressao'],'bloco':m['bloco'],'entradas':len(m['entradas']),'flags':fl}
    return {'estado':'fora_do_escopo'}

def compare(old,new,*,reader=analyze,verify=snapshot):
    if old.get('version')!=1 or new.get('version')!=1:raise ValueError('versão inválida')
    delta=new['timestamp']-old['timestamp']
    if delta<MIN_INTERVAL:raise ValueError('duas observações separadas por pelo menos 60 s')
    results={}
    for j in ALIASES:
        before={x['path']:x for x in old['jogos'][j]};items=[]
        for x in new['jogos'][j]:
            p=Path(x['path']);prev=before.get(str(p));r={'path':str(p),'estado':'instavel_ou_novo','metadados':[],'download_confirmado':False}
            if 'erro' in x:r.update(estado='erro',erro=x['erro'])
            elif x['incomplete_markers']:r['estado']='marcador_incompleto'
            elif prev and prev.get('fingerprint')==x['fingerprint']:
                r['estado']='estavel_na_observacao'
                try: still_same=verify(p)['fingerprint']==x['fingerprint']
                except (OSError,ValueError):still_same=False
                if not still_same:
                    r['estado']='mudou_antes_da_leitura';items.append(r);continue
                for m in x['metadata']:
                    q=p if m['rel']=='.' else p.joinpath(*m['rel'].split('/'))
                    try:
                        if m['rel']!='.' and (p not in q.resolve().parents or unsafe(q)):raise ValueError('metadado fora da origem')
                        st=q.stat()
                        if st.st_size!=m['size'] or st.st_mtime_ns!=m['mtime_ns']:raise ValueError('arquivo mudou')
                        value=reader(q,m['suffix'],j)
                        after=q.stat()
                        if (after.st_size,after.st_mtime_ns)!=(st.st_size,st.st_mtime_ns):raise ValueError('arquivo mudou durante leitura')
                        r['metadados'].append({'rel':m['rel'],'resumo':value})
                    except (OSError,ValueError,ImportError,AttributeError,TypeError,KeyError,UnicodeError) as e:r['metadados'].append({'rel':m['rel'],'erro':str(e)[:300]})
                try:unchanged=verify(p)['fingerprint']==x['fingerprint']
                except (ValueError,OSError):unchanged=False
                if not unchanged:r.update(estado='mudou_durante_leitura',metadados=[])
            items.append(r)
        results[j]=items
    return {'version':1,'intervalo_s':delta,'jogos':results,'certificacao':False,'observacao':'Estável não prova download completo; confirmar no cliente.'}

def write_new(path,data):
    with Path(path).open('x',encoding='utf-8') as f:json.dump(data,f,ensure_ascii=False,indent=2)

def main(argv=None):
    p=argparse.ArgumentParser();s=p.add_subparsers(dest='cmd',required=True)
    a=s.add_parser('snapshot');a.add_argument('--root',required=True);a.add_argument('--origem',action='append',default=[],help='jogo=caminho; repetível');a.add_argument('--output',required=True)
    a=s.add_parser('comparar');a.add_argument('--antes',required=True);a.add_argument('--depois',required=True);a.add_argument('--output',required=True)
    args=p.parse_args(argv)
    if args.cmd=='snapshot':
        d={}
        for v in args.origem:
            j,sep,path=v.partition('=')
            if not sep:raise ValueError('use jogo=caminho')
            d.setdefault(j,[]).append(path)
        result=scan(args.root,d)
    else:
        def read(f):
            p=Path(f)
            if p.stat().st_size>8*1024*1024:raise ValueError('snapshot grande')
            return json.loads(p.read_text(encoding='utf-8'))
        result=compare(read(args.antes),read(args.depois))
    write_new(args.output,result);return 0
if __name__=='__main__':raise SystemExit(main())
