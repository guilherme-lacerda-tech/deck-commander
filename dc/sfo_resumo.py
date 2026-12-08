"""Bounded, clear PARAM.SFO reader; no extraction of encrypted content."""
import struct
from pathlib import Path

def resumir_bytes(data):
    if not 20<=len(data)<=65536: raise ValueError('tamanho SFO inválido')
    magic,ver,keys,values,count=struct.unpack_from('<4sIIII',data)
    if magic!=b'\0PSF' or ver not in (0x101,0x100) or not 20+16*count<=keys<=values<=len(data): raise ValueError('cabeçalho SFO inválido')
    campos={}
    for i in range(count):
        ko,fmt,n,cap,vo=struct.unpack_from('<HHIII',data,20+16*i)
        k=keys+ko; v=values+vo
        if not keys<=k<values or not 0<=n<=cap or v+cap>len(data): raise ValueError('entrada SFO inválida')
        end=data.find(b'\0',k,values)
        if end<=k: raise ValueError('chave SFO inválida')
        try:
            key=data[k:end].decode('utf-8'); raw=data[v:v+n]
            if fmt==0x204:
                if not raw.endswith(b'\0') or b'\0' in raw.rstrip(b'\0'): raise ValueError('texto SFO inválido')
                value=raw.rstrip(b'\0').decode('utf-8')
            elif fmt==0x404 and n==4: value=struct.unpack('<I',raw)[0]
            elif fmt==0x004: value=raw.hex()
            else: raise ValueError('tipo SFO não suportado')
        except UnicodeError as e: raise ValueError('codificação SFO inválida') from e
        if key in campos: raise ValueError('chave SFO duplicada')
        campos[key]=value
    return dict(title_id=campos.get('TITLE_ID'),titulo=campos.get('TITLE'),versao=campos.get('APP_VER') or campos.get('VERSION'),categoria=campos.get('CATEGORY'),campos=campos)

def resumir(caminho):
    with open(caminho,'rb') as f: return resumir_bytes(f.read(65537))
