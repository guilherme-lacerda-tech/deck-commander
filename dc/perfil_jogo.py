import re,copy

def validar(p):
    if not isinstance(p,dict) or not isinstance(p.get('jogo'),str) or not p['jogo'].strip():raise ValueError('jogo inválido')
    keys='serial elf_sha256 elf_sha1 overlays patches escala texturas'.split()
    if any(k not in p for k in keys):raise ValueError('campos ausentes')
    for k in keys:
        v=p[k]
        if v is None:continue
        if k in ('serial','texturas'):ok=isinstance(v,str) and (k!='serial' or bool(v.strip()))
        elif k.startswith('elf_sha'):ok=isinstance(v,str) and re.fullmatch('[0-9a-fA-F]{%d}'%(64 if k=='elf_sha256' else 40),v) is not None
        elif k in ('overlays','patches'):ok=isinstance(v,list) and all(isinstance(x,dict) for x in v)
        else:ok=type(v) is int and 1<=v<=8
        if not ok:raise ValueError('campo inválido: '+k)
    return copy.deepcopy(p)
