"""Planejamento do runtime existente; nenhuma execução neste módulo."""
import re,shlex
from pathlib import Path,PurePosixPath
from dc.perfil_jogo import validar
JOGOS={
 'gow1':('SCUS-97399',('--fullscreen','--widescreen'),{'PS2_PCSX2GS_WIDE':'1'}),
 'gow2':('SCUS-97481',('--fullscreen','--widescreen'),{'PS2_PCSX2GS_WIDE':'1'}),
 'dmc3':('SLUS-21361',('--fullscreen','--ntsc'),{}),
 'sotc':('SCUS-97472',('--fullscreen',),{'PS2_PCSX2GS_TEX_BASE':'1'}),
}
def edicao(j,serial_confirmado=None):
    sid,opts,extra=JOGOS[j]
    if j=='dmc3' and serial_confirmado and _serial(serial_confirmado)=='SLES54186':
        return 'SLES-54186',('--fullscreen','--pal'),extra
    if serial_confirmado is not None and _serial(serial_confirmado)!=_serial(sid):raise ValueError('serial divergente do runtime observado; confirmar edição antes de executar')
    return sid,opts,extra

def caminho(p):
    if not isinstance(p,str) or not p.startswith('/') or p.startswith('//') or '\\' in p or any(ord(c)<32 or ord(c)==127 for c in p) or '..' in p.split('/') or not p.strip('/'):raise ValueError('caminho POSIX absoluto inválido')
    return PurePosixPath(p)
def dentro(p,root):
    p=caminho(str(p));root=caminho(str(root))
    if p==root or root not in p.parents:raise ValueError('caminho fora da raiz autorizada')
    return str(p)
def _serial(s):return re.sub(r'[-_. ]','',s).upper()
def planejar(perfil,raiz,*,pasta_execucao=None,mesh_swap=None,cutscene_hd=None,opcoes_env=None):
    p=validar(perfil);j=p['jogo'];root=caminho(raiz)
    if j not in JOGOS:raise ValueError('jogo fora da tabela')
    serial,opts,extra=edicao(j,p['serial'])
    if p['serial'] is not None and _serial(p['serial'])!=_serial(serial):raise ValueError('serial divergente do runtime observado; confirmar edição antes de executar')
    game=root/'games'/j;binary=root/'build'/('native-'+j)/'ps2run';disc=game/'disc.iso'
    run=None if pasta_execucao is None else caminho(dentro(pasta_execucao,root/'work'/'dc-runs'))
    env=dict(PS2_GS='pcsx2',PS2_SCALE=str(p['escala'] or 2),PS2_PCSX2GS_VSYNC='1',PS2_PCSX2GS_REMASTER='1',PS2_PCSX2GS_SERIAL=serial,PS2_PCSX2GS_TEX=str(game/'tex_hd'),**extra)
    for k,v in [('PS2_MESH_SWAP',mesh_swap),('PS2_CUTSCENE_HD',cutscene_hd)]:
        if v is not None:
            if j!='gow1':raise ValueError('extra não registrado para jogo')
            env[k]=dentro(v,game)
    if opcoes_env is not None:
        if not isinstance(opcoes_env,dict):raise ValueError('ENV inválido')
        limits={'PS2_PCSX2GS_CAS':(0,100),'PS2_PCSX2GS_FXAA':(0,1),'PS2_PCSX2GS_COR':(0,1),'PS2_PCSX2GS_TEX_LOG':(0,1),'PS2_PCSX2GS_TEX_ASYNC':(0,1),'PS2_FRAME_LATENCY':(1,8)}
        for k,v in opcoes_env.items():
            if k not in limits or type(v)is not int or not limits[k][0]<=v<=limits[k][1]:raise ValueError('ENV não autorizado: '+str(k))
            env[k]=str(v)
    if run is not None:
        env['PS2_QUEDAS']=str(run/'quedas.log');env['PS2_PCSX2GS_SNAP']=str(run/'fotos')
    memcard=str(run/(j+'.ps2') if run else game/(j+'.ps2'))
    args=[str(binary),'--disc',str(disc),*opts,'--no-record','--game-dir',str(game),'--memcard',memcard]
    command=['distrobox','enter','dcbuild','--','bash','-lc','cd '+shlex.quote(str(root))+' && exec '+shlex.join(['env',*[f'{k}={v}' for k,v in env.items()],*args])]
    faltam=[]
    if p['serial'] is None:faltam.append('serial_confirmado')
    if j=='gow1':faltam.extend(k for k in ('PS2_MESH_SWAP','PS2_CUTSCENE_HD') if k not in env)
    return dict(jogo=j,serial=serial,identidade_confirmada=p['serial'] is not None,elf_sha256=p['elf_sha256'],cwd=str(root),argv=command,ps2run_argv=args,env=env,opcoes=list(opts),disco=str(disc),memcard=memcard,pasta_execucao=str(run) if run else None,faltam=faltam)
def atalhos(perfil,raiz,destino,**opcoes):
    plano=planejar(perfil,raiz,**opcoes)
    # Reconstruct command from validated data; never accept arbitrary command text.
    if not isinstance(plano,dict) or plano.get('jogo') not in JOGOS or plano.get('identidade_confirmada') is not True or not isinstance(plano.get('argv'),list) or not all(isinstance(x,str) and not any(ord(c)<32 for c in x) for x in plano['argv']):raise ValueError('plano inválido/identidade pendente')
    p=Path(destino)
    if not p.is_dir() or any(x.is_symlink() or (hasattr(x,"is_junction") and x.is_junction()) for x in (p.absolute(),*p.absolute().parents)):raise ValueError('pasta de atalhos inválida')
    j=plano['jogo'];sh=p/(j+'.sh');desktop=p/(j+'.desktop')
    if any(f.exists() or f.is_symlink() for f in (sh,desktop)):raise ValueError('atalho existente')
    # Desktop Exec quoting: escape reserved chars at the argument layer, then backslashes for value parsing.
    def quote(a):
        a=a.replace('%','%%');a=''.join('\\'+c if c in '\\"$`' else c for c in a)
        return '"'+a.replace('\\','\\\\')+'"'
    txt='[Desktop Entry]\nType=Application\nName=Deck Commander '+j+'\nTerminal=false\nExec='+ ' '.join(quote(a) for a in plano['argv'])+'\n'
    created=[]
    try:
        for f,s in ((sh,'#!/bin/sh\nexec '+shlex.join(plano['argv'])+'\n'),(desktop,txt)):
            with f.open('x',encoding='utf-8',newline='\n') as h:
                created.append(f);h.write(s)
        sh.chmod(0o700);desktop.chmod(0o700)
    except OSError:
        for f in created:f.unlink(missing_ok=True)
        raise
    return dict(sh=str(sh),desktop=str(desktop))
