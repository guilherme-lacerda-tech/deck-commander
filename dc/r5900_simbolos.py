import struct
from pathlib import Path
from dc import elf_segmentos
def tabela(caminho):
    h=elf_segmentos.resumir(caminho)
    if (h.get('bits'),h.get('endian'),h.get('machine'))!=(32,'little',8):raise ValueError('ELF incompatível')
    p=Path(caminho);n=p.stat().st_size
    with p.open('rb') as f:
        budget=64*1024*1024
        def read(o,s):
            nonlocal budget
            if o<0 or s<0 or s>16*1024*1024 or o+s>n or s>budget:raise ValueError('limites ELF')
            budget-=s
            f.seek(o);b=f.read(s)
            if len(b)!=s:raise ValueError('truncado')
            return b
        b=read(0,52);off=struct.unpack_from('<I',b,32)[0];sz,c=struct.unpack_from('<HH',b,46)
        if not c:return dict(simbolos=[],relocacoes=[])
        if sz!=40 or c>4096:raise ValueError('seções inválidas')
        sh=list(struct.iter_unpack('<10I',read(off,40*c)));tables={};symbols=[];rel=[]
        for j,s in enumerate(sh):
            if s[1] not in (2,11):continue
            if s[6]>=c or sh[s[6]][1]!=3 or s[9]!=16 or s[5]%16:raise ValueError('SYMTAB inválida')
            st=sh[s[6]];strings=read(st[4],st[5]);table=[]
            for a,v,t,i,other,sec in struct.iter_unpack('<IIIBBH',read(s[4],s[5])):
                e=strings.find(b'\0',a)
                if e<0 or a>=len(strings):raise ValueError('nome inválido')
                name=strings[a:e].decode('utf-8','replace');table.append(name);symbols.append(dict(nome=name,valor=v,tamanho=t,info=i,secao=sec))
            tables[j]=table
        for s in sh:
            if s[1] not in (4,9):continue
            sz=12 if s[1]==4 else 8
            if s[9]!=sz or s[5]%sz or s[6] not in tables:raise ValueError('relocação inválida')
            for row in struct.iter_unpack('<IIi' if sz==12 else '<II',read(s[4],s[5])):
                o,i=row[:2];t=tables[s[6]]
                if i>>8>=len(t):raise ValueError('símbolo inválido')
                rel.append(dict(offset=o,tipo=i&255,simbolo=t[i>>8],addend=row[2] if sz==12 else None))
    return dict(simbolos=symbols,relocacoes=rel)
