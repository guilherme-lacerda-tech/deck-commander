import json,re
from pathlib import Path
from dc import politica_arte_v2

def executar(perfil,iso,saida,ffmpeg,esrgan,*,api=None):
    p=perfil.get('plataforma')
    if not politica_arte_v2.decidir(p,'modernizar'):return dict(estado='bloqueado_politica',mapa={})
    if perfil.get('jogo')!='gow1' or p.lower()!='ps2':return dict(estado='bloqueado_engine',mapa={})
    i,s=Path(iso),Path(saida)
    if not i.is_file() or i.is_symlink() or s.is_symlink() or i.resolve()==s.resolve() or (s.exists() and not s.is_dir()):raise ValueError('origem/destino inválido')
    if api is None:from dc import cutscene_hd as api
    api.ampliar(i,s,ffmpeg,esrgan)
    manifest=s/'manifesto.json'
    if manifest.is_symlink() or not manifest.is_file():raise ValueError('manifesto ausente')
    with manifest.open('rb') as f:b=f.read(1048577)
    if len(b)>1048576:raise ValueError('manifesto grande')
    def unique(pairs):
        d={}
        for k,v in pairs:
            if k in d:raise ValueError('chave duplicada')
            d[k]=v
        return d
    dados=json.loads(b,object_pairs_hook=unique);mapa={}
    if not isinstance(dados,dict):raise ValueError('manifesto inválido')
    for base,r in dados.items():
        if not re.fullmatch(r'[A-Za-z0-9_-]+',base) or not isinstance(r,dict):raise ValueError('nome inválido')
        n=r.get('nome');q=r.get('quadros')
        if not isinstance(n,str) or not re.fullmatch(r'[A-Za-z0-9_.-]+\.pss',n,re.I) or type(q) is not int or q<=0:raise ValueError('entrada inválida')
        if any(type(r.get(k)) is not int or r[k]<(1 if k=='setores' else 0) for k in ('lba','setores')):raise ValueError('intervalo inválido')
        v=s/(base+'.mp4');k=n.upper()
        if k in mapa or not v.is_file() or v.is_symlink() or v.resolve().parent!=s.resolve():raise ValueError('vídeo inválido')
        mapa[k]=v.name
    return dict(estado='gerado_nao_validado',mapa=mapa)
