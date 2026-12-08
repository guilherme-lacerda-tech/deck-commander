"""Read only explicitly clear PS3 disc ranges. No decryption."""
import os,struct,re
from dc.sfo_resumo import resumir_bytes
B=2048

def _map(f):
    size=os.fstat(f.fileno()).st_size
    if size<B or size%B: raise ValueError('tamanho ISO inválido')
    f.seek(0); b=f.read(B); n=struct.unpack_from('>I',b)[0]
    if not 1<=n<=127: raise ValueError('mapa inválido')
    clear=[struct.unpack_from('>II',b,8+i*8) for i in range(n)]; prev=-1; out=[]; total=size//B
    for a,z in clear:
        if not prev<a<=z<total or prev==-1 and a!=0: raise ValueError('mapa inválido')
        if a>prev+1: out.append(dict(inicio=prev+1,fim=a-1,cifrada=True))
        out.append(dict(inicio=a,fim=z,cifrada=False));prev=z
    if prev<total-1: out.append(dict(inicio=prev+1,fim=total-1,cifrada=True))
    return size,clear,out

def _read(f,m,off,n):
    size,clear,_=m
    if type(off)is not int or type(n)is not int or off<0 or n<0 or n>1048576 or off+n>size: raise ValueError('intervalo inválido')
    if n and not any(a*B<=off and off+n<=(z+1)*B for a,z in clear): raise ValueError('região cifrada')
    f.seek(off);b=f.read(n)
    if len(b)!=n: raise ValueError('ISO truncada')
    return b

def ler_claro(iso,offset,tamanho):
    with open(iso,'rb') as f:return _read(f,_map(f),offset,tamanho)

def _dual(b,o,n):
    a=int.from_bytes(b[o:o+n],'little');z=int.from_bytes(b[o+n:o+2*n],'big')
    if a!=z:raise ValueError('endian divergente')
    return a

def info(iso):
    with open(iso,'rb') as f:
        m=_map(f); b=_read(f,m,16*B,B); total=_dual(b,80,4)
        if b[:7]!=b'\1CD001\1' or b[40:72].rstrip(b' \0')!=b'PS3VOLUME' or _dual(b,128,2)!=B or not 17<=total<=m[0]//B:raise ValueError('PVD inválido')
        budget=32*1024*1024; count=0
        def rec(b):
            if len(b)<34 or b[0]!=len(b) or b[1] or b[25]&128 or b[26:28]!=b'\0\0' or not 1<=b[32]<=len(b)-33:raise ValueError('registro inválido')
            off=_dual(b,2,4)*B;n=_dual(b,10,4)
            if off+n>total*B:raise ValueError('registro fora do volume')
            name=re.sub(r';\d+$','',b[33:33+b[32]].decode('ascii'))
            return name,off,n,bool(b[25]&2)
        def locate(parent,name,isdir):
            nonlocal budget,count
            _,off,n,d=parent
            if not d or n>budget:raise ValueError('diretório inválido')
            budget-=n; matches=[]
            for i in range(0,n,B):
                data=_read(f,m,off+i,min(B,n-i));p=0
                while p<len(data) and data[p]:
                    k=data[p]
                    if p+k>len(data):raise ValueError('registro cruza setor')
                    r=rec(data[p:p+k]);p+=k;count+=1
                    if count>100000:raise ValueError('limite de registros')
                    if r[0].casefold()==name.casefold():matches.append(r)
            if len(matches)>1 or matches and matches[0][3]!=isdir:raise ValueError('entrada ambígua')
            return matches[0] if matches else None
        root=rec(b[156:156+b[156]]); g=locate(root,'PS3_GAME',True); sfo=locate(g,'PARAM.SFO',False) if g else None
        title=None
        if sfo:
            if not 20<=sfo[2]<=65536:raise ValueError('SFO inválido')
            title=resumir_bytes(_read(f,m,sfo[1],sfo[2]))['title_id']
        return dict(volume='PS3VOLUME',blocos=total,bloco_bytes=B,regioes=m[2],param_sfo=bool(sfo),title_id=title)
