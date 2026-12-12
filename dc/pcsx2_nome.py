import re

def nome(tex,bits,clut=None,mip=0,regiao=None,ext='png'):
    if type(tex) is not int or not 0<=tex<2**64 or type(bits) is not int or not 0<=bits<2**32 or (clut is not None and (type(clut) is not int or not 0<=clut<2**64)) or type(mip) is not int or not 0<=mip<=15 or ext not in ('png','dds'):raise ValueError('nome inválido')
    if regiao is not None and (not isinstance(regiao,tuple) or len(regiao)!=2 or any(type(x) is not int or not 1<=x<=4096 for x in regiao)):raise ValueError('região inválida')
    return f'{tex:x}'+(f'-{clut:x}' if clut is not None else '')+(f'-r{regiao[0]}x{regiao[1]}' if regiao else '')+f'-{bits:08x}'+(f'-mip{mip}' if mip else '')+'.'+ext

def ler(nome):
    s=nome
    m=re.fullmatch(r'([0-9a-f]{1,16})(?:-([0-9a-f]{1,16}))?(?:-r([0-9]{1,4})x([0-9]{1,4}))?-([0-9a-f]{8})(?:-mip([0-9]{1,2}))?\.(png|dds)',s) if isinstance(s,str) else None
    if not m:raise ValueError('nome inválido')
    t,c,w,h,b,mi,e=m.groups();r=dict(tex=int(t,16),bits=int(b,16),clut=int(c,16) if c else None,mip=int(mi) if mi else 0,regiao=(int(w),int(h)) if w else None,ext=e)
    if _formatar(**r)!=s:raise ValueError('nome não canônico')
    return r

_formatar = nome
