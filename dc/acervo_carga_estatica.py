"""Estimate asset inventory from published clear directory metadata, never GPU FPS."""
from pathlib import PurePosixPath

EXT={'texturas':{'.dds','.png','.tga','.ktx','.ktx2','.gtf','.gnf','.tex'},'audio':{'.wav','.vag','.xvag','.wem','.at9','.ogg','.mp3','.bnk'},'video':{'.bik','.bk2','.mp4','.m2v','.pam','.pss'},'malhas':{'.obj','.glb','.gltf','.mesh','.mdl'}}

def resumir(entradas):
    grupos={k:{'entradas':0,'bytes':0} for k in (*EXT,'desconhecido','cifrado')}; n=0
    for e in entradas:
        n+=1
        if n>1_000_000:raise ValueError('inventário grande')
        size=e['tamanho'];name=e.get('nome','')
        if type(size)is not int or size<0 or not isinstance(name,str):raise ValueError('entrada inválida')
        suffix=PurePosixPath(name).suffix.lower()
        k='cifrado' if e.get('cifrada',False) else next((k for k,ext in EXT.items() if suffix in ext),'desconhecido')
        grupos[k]['entradas']+=1;grupos[k]['bytes']+=size
    return dict(grupos=grupos,total_entradas=n,total_bytes=sum(v['bytes'] for v in grupos.values()),metodo='tamanhos declarados; não mede VRAM, banda, descompressão ou FPS',certificado=False)
