import re
from pathlib import Path
from dc import fabrica_checkpoint, fabrica_etapas

def _sha(s): return isinstance(s,str) and re.fullmatch(r'[0-9a-fA-F]{64}',s) is not None

def executar(etapas,ate,path,handlers,verificar,dry_run=False):
    if not isinstance(handlers,dict) or not callable(verificar): raise ValueError('integração inválida')
    path=Path(path).absolute()
    if path.is_symlink() or (path.exists() and (not path.is_file() or path.stat().st_size>32*1024*1024)): raise ValueError('checkpoint inválido')
    estado=fabrica_checkpoint.carregar(path)
    if not isinstance(estado,dict): raise ValueError('checkpoint inválido')
    # Revalidar antes de planejar; dry-run não executa handlers nem grava.
    for k,c in list(estado.items()):
        if not isinstance(c,dict) or not _sha(c.get('sha256')) or c.get('verificado') is not True or verificar(k,c['sha256']) is not True:
            estado.pop(k)
    plano=fabrica_etapas.planejar(etapas,ate,estado)
    if dry_run: return plano
    # Descendentes, mesmo os que estão além do alvo.
    invalidos={e['id'] for e in plano if e['estado']=='executar'}
    for e in etapas:
        if any(d in invalidos for d in e['depende']): invalidos.add(e['id'])
    antes=fabrica_checkpoint.carregar(path)
    for k in invalidos: estado.pop(k,None)
    if estado!=antes: fabrica_checkpoint.gravar(path,estado)
    por_id={e['id']:e for e in etapas}; saida=[]
    for p in plano:
        k=p['id']
        if p['estado']=='reutilizar': saida.append(p); continue
        fn=handlers.get(k)
        if not callable(fn): return saida+[dict(id=k,estado='bloqueado')]
        sha=fn()
        if not _sha(sha) or verificar(k,sha) is not True: return saida+[dict(id=k,estado='bloqueado')]
        estado[k]=dict(fingerprint=por_id[k]['fingerprint'],sha256=sha,verificado=True)
        fabrica_checkpoint.gravar(path,estado)
        saida.append(dict(id=k,estado='concluido'))
    return saida
