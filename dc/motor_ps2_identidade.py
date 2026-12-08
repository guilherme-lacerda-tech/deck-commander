"""Read-only PS2 disc identity. Self-contained for execution on the Deck."""
import hashlib, os, re, struct
from pathlib import Path

JOGOS={'gow1':'SCUS-97399','gow2':'SCUS-97481','dmc3':'SLUS-21361','sotc':'SCUS-97472'}

EDICOES={k:frozenset([v]) for k,v in JOGOS.items()}
EDICOES['dmc3']=frozenset(('SLUS-21361','SLES-54186'))

def resolver_disco(caminho,raizes):
    """Only the disc leaf may be a symlink. Canonical allowed roots, no chains."""
    p=Path(caminho)
    if not p.is_absolute() or any(x.is_symlink() for x in p.parents):raise ValueError('diretório de disco inseguro')
    if p.is_symlink():
        target=Path(os.readlink(p));target=target if target.is_absolute() else p.parent/target
        target=Path(os.path.abspath(target))
        if any(x.is_symlink() for x in (target,*target.parents)):raise ValueError('cadeia de symlinks não permitida')
        roots=[Path(x) for x in raizes]
        if not any(r.is_absolute() and r.is_dir() and r.resolve()==r and r in target.parents for r in roots):raise ValueError('alvo fora da allowlist')
    else:target=p
    if not target.is_file() or target.resolve()!=target:raise ValueError('disco inválido')
    return target

def serial(s):
    if not isinstance(s,str) or not re.fullmatch(r'[A-Za-z]{4}[-_ ]?\d{3}[. ]?\d{2}',s):raise ValueError('serial inválido')
    x=re.sub(r'[-_. ]','',s).upper();return x[:4]+'-'+x[4:]

def sha256(caminho):
    h=hashlib.sha256()
    with open(caminho,'rb') as f:
        for b in iter(lambda:f.read(1048576),b''):h.update(b)
    return h.hexdigest()

def disco(caminho):
    """ISO9660 plain 2048-byte sectors. No extraction; hash the actual boot ELF."""
    with open(caminho,'rb') as f:
        size=os.fstat(f.fileno()).st_size; budget=32*1024*1024; count=0
        def read(o,n):
            if o<0 or n<0 or o+n>size or n>1048576:raise ValueError('ISO truncada/limite')
            f.seek(o);b=f.read(n)
            if len(b)!=n:raise ValueError('ISO truncada')
            return b
        def dual(b,o,n):
            a=int.from_bytes(b[o:o+n],'little'); c=int.from_bytes(b[o+n:o+2*n],'big')
            if a!=c:raise ValueError('ISO endian divergente')
            return a
        def record(b):
            if len(b)<34 or b[0]!=len(b) or b[1]!=0 or b[26:28]!=b'\0\0' or b[25]&128:raise ValueError('registro ISO não suportado')
            lba,n=dual(b,2,4),dual(b,10,4); k=b[32]
            if not k or 33+k>len(b) or lba*2048+n>size:raise ValueError('registro ISO inválido')
            name=b[33:33+k].decode('ascii');return name,lba*2048,n,bool(b[25]&2)
        root=None
        for sec in range(16,80):
            b=read(sec*2048,2048)
            if b[1:7]!=b'CD001\1':raise ValueError('ISO9660 inválida')
            if b[0]==1:
                if dual(b,128,2)!=2048:raise ValueError('setor não suportado')
                root=record(b[156:156+b[156]]);break
            if b[0]==255:break
        if root is None:raise ValueError('PVD ausente')
        def clean(n):return re.sub(r';\d+$','',n).casefold()
        def locate(parts):
            nonlocal budget,count
            cur=root;visited=set()
            for part in parts:
                _,start,n,d=cur
                if not d or start in visited or n>budget:raise ValueError('diretório inválido')
                visited.add(start);budget-=n; matches=[]
                for i in range(0,n,2048):
                    b=read(start+i,min(2048,n-i));pos=0
                    while pos<len(b) and b[pos]:
                        k=b[pos]
                        if pos+k>len(b):raise ValueError('registro cruza setor')
                        r=record(b[pos:pos+k]);pos+=k;count+=1
                        if count>100000:raise ValueError('limite de registros')
                        if clean(r[0])==clean(part):matches.append(r)
                if len(matches)!=1:raise ValueError('arquivo ausente ou ambíguo: '+part)
                cur=matches[0]
            return cur
        _,o,n,d=locate(['SYSTEM.CNF'])
        if d or not 0<n<=65536:raise ValueError('SYSTEM.CNF inválido')
        text=read(o,n).decode('ascii'); fields={}
        for line in text.splitlines():
            k,sep,v=line.partition('='); k=k.strip().upper()
            if sep:
                if k in fields:raise ValueError('chave CNF duplicada')
                fields[k]=v.strip()
        boot=fields.get('BOOT2','');m=re.fullmatch(r'cdrom0:[\\/](.+)',boot,re.I)
        if not m:raise ValueError('BOOT2 inválido')
        parts=re.split(r'[\\/]',m[1]);last=re.sub(r';\d+$','',parts[-1])
        if len(parts)>64 or any(not re.fullmatch(r'[A-Za-z0-9_.-]+(?:;\d+)?',p) or p in ('.','..') for p in parts):raise ValueError('caminho BOOT2 inválido')
        sid=serial(last);_,o,n,d=locate(parts)
        if d or n<16 or n>512*1024*1024 or read(o,4)!=b'\x7fELF':raise ValueError('boot ELF inválido')
        h=hashlib.sha256();s=hashlib.sha1()
        for i in range(0,n,1048576):
            b=read(o+i,min(1048576,n-i));h.update(b);s.update(b)
        return dict(serial=sid,boot=boot,elf_sha256=h.hexdigest(),elf_sha1=s.hexdigest(),versao=fields.get('VER'))

def confirmar(perfil,identidade):
    """No automatic edition switch. Require approved expected hashes if present."""
    j=perfil['jogo'];expected=identidade['serial']
    if expected not in EDICOES.get(j,()) or perfil.get('serial') is not None and serial(perfil['serial'])!=expected:raise ValueError('edição divergente; revisão do perfil/build obrigatória')
    for k,n in (('elf_sha256',64),('elf_sha1',40)):
        v=identidade.get(k)
        if not isinstance(v,str) or not re.fullmatch('[0-9a-f]{%d}'%n,v) or perfil.get(k) is not None and perfil[k].lower()!=v:raise ValueError('hash ELF divergente')
    return dict(perfil,serial=expected,elf_sha256=identidade['elf_sha256'],elf_sha1=identidade['elf_sha1'])
