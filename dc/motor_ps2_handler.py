"""Adapter for a trusted runner. Does not execute subprocesses or certify a game."""
import hashlib,json,re
from pathlib import Path
from dc import motor_ps2_config,motor_ps2_quedas,motor_ps2_cobertura,registro_handlers_v2

def _json(d):return (json.dumps(d,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n').encode('utf-8')
def _link(p):
    return p.is_symlink() or (hasattr(p,"is_junction") and p.is_junction())
def _root(p):
    p=Path(p).absolute()
    if not p.is_dir() or any(_link(x) for x in (p,*p.parents)):raise ValueError('raiz de evidências inválida')
    return p.resolve()
def _file(p,root,maxsize):
    if not isinstance(p,str) or not p or '\\' in p or ':' in p or Path(p).is_absolute() or '..' in p.split('/') or any(ord(c)<32 for c in p):raise ValueError('caminho de evidência inválido')
    f=root.joinpath(*p.split('/'))
    if root not in f.resolve().parents or any(_link(x) for x in (f,*f.parents)) or not f.is_file() or f.stat().st_size>maxsize:raise ValueError('evidência fora do escopo/limite')
    h=hashlib.sha256();n=0
    with f.open('rb') as s:
        for b in iter(lambda:s.read(1024*1024),b''):
            n+=len(b)
            if n>maxsize:raise ValueError('evidência grande')
            h.update(b)
    return f,dict(arquivo=p,sha256=h.hexdigest(),bytes=n)

def executar(perfil,config,*,runner=None,autorizar=None,dry_run=True):
    if not isinstance(config,dict) or not {'raiz','raiz_evidencias','run_id','timeout_s'}<=config.keys() or not isinstance(config['run_id'],str) or not re.fullmatch('[A-Za-z0-9_-]{1,64}',config['run_id']) or type(config['timeout_s']) is not int or not 1<=config['timeout_s']<=14400 or type(dry_run)is not bool:raise ValueError('config inválida')
    run=config['run_id'];raiz=motor_ps2_config.caminho(config['raiz']);remote=str(raiz/'work'/'dc-runs'/run)
    plano=motor_ps2_config.planejar(perfil,str(raiz),pasta_execucao=remote,mesh_swap=config.get('mesh_swap'),cutscene_hd=config.get('cutscene_hd'),opcoes_env=config.get('opcoes_env'))
    request=dict(plano=plano,run_id=run,timeout_s=config['timeout_s'],raiz_evidencias=str(config['raiz_evidencias']),requisitos_runner=['confinar caminhos e verificar symlinks no Deck','validar identidade do disco e build','criar workspace remoto exclusivo','montar/usar ISO e recursos originais em somente leitura','isolar gravações e memcard','timeout e parada apenas do processo iniciado','coletar arquivos no diretório local autorizado'])
    if dry_run:return dict(estado='planejado',certificado=False,**request)
    if not callable(runner) or not callable(autorizar) or plano['identidade_confirmada'] is not True or not isinstance(plano['elf_sha256'],str) or autorizar(json.loads(_json(request))) is not True:raise ValueError('execução não autorizada/identidade pendente')
    base=_root(config['raiz_evidencias']);dest=base/run
    if dest.exists() or _link(dest):raise ValueError('execução já existe; não sobrescrever')
    dest.mkdir(mode=0o700)
    # Runner MUST enforce the timeout, read-only inputs, remote confinement and process ownership.
    result=runner(json.loads(_json(request)),timeout_s=config['timeout_s'],destino=dest)
    if not isinstance(result,dict) or type(result.get('returncode'))is not int or type(result.get('timeout'))is not bool or result.get('isolamento_confirmado') is not True or result.get('identidade_confirmada') is not True:raise ValueError('resultado do runner não comprovado')
    if _link(dest) or dest.resolve()!=base/run or _root(dest)!=base/run:raise ValueError('diretório de evidências substituído')
    if result['timeout'] or result['returncode']!=0:raise ValueError('execução interrompida/falhou; preservar evidências brutas')
    fotos=result.get('fotos',[])
    if not isinstance(fotos,list) or len(fotos)>2000 or any(not isinstance(x,str) for x in fotos):raise ValueError('fotos inválidas')
    names=[result.get('log'),result.get('quedas'),*fotos]
    if any(not isinstance(x,str) for x in names) or len(set(names))!=len(names) or 'evidencia.json' in names:raise ValueError('arquivos inválidos')
    log,logmeta=_file(names[0],dest,64*1024*1024);quedas,qmeta=_file(names[1],dest,32*1024*1024)
    if not logmeta['bytes']:raise ValueError('log vazio')
    fm=[]
    for f in fotos:
        path,meta=_file(f,dest,64*1024*1024)
        with path.open('rb') as h:magic=h.read(8)
        if not (magic==b'\x89PNG\r\n\x1a\n' or magic.startswith(b'\xff\xd8\xff')):raise ValueError('foto sem assinatura PNG/JPEG')
        fm.append(meta)
    q=motor_ps2_quedas.ler(quedas);c=motor_ps2_cobertura.ler(log,irx_esperados=config.get('irx_esperados'))
    report=dict(estado='execucao_observada',certificado=False,jogo=perfil['jogo'],run_id=run,plano=plano,returncode=result['returncode'],arquivos=[logmeta,qmeta,*fm],quedas=dict(linhas_invalidas=q['linhas_invalidas'],**motor_ps2_quedas.agregar(q['trechos'],cenas=config.get('cenas'))),cobertura=c,pendencias=['validar_cena_deck','campanha','controles','audio','gate_desempenho'])
    b=_json(report)
    with (dest/'evidencia.json').open('xb') as f:f.write(b)
    return dict(report,sha256=hashlib.sha256(b).hexdigest(),manifesto=str(dest/'evidencia.json'))

def registrar(handlers,motor,verificar):
    """Extensão explícita do registry publicado, sem mutá-lo."""
    if not callable(motor) or not callable(verificar):raise ValueError('integração inválida')
    r=registro_handlers_v2.registrar(handlers,verificar)
    def run():
        v=motor();sha=v.get('sha256') if isinstance(v,dict) and v.get('estado')=='execucao_observada' else None
        if not isinstance(sha,str) or not re.fullmatch('[0-9a-f]{64}',sha) or verificar('motor_ps2',sha) is not True:raise ValueError('evidência não verificada')
        return sha
    r['handlers']['motor_ps2']=run;n=r['niveis']['Native'];n.insert(n.index('gate_deck'),'motor_ps2')
    return r


def executar_fabrica(argv,*,perfil,config,handlers,verificar,runner=None,autorizar=None,cli=None):
    """Entry point for a trusted host bootstrap; keeps dc.fabrica unchanged."""
    if not isinstance(argv,list) or not argv or not isinstance(perfil,dict) or argv[0]!=perfil.get('jogo'):raise ValueError('jogo divergente')
    if not isinstance(handlers,dict) or not callable(verificar):raise ValueError('registro inválido')
    if cli is None:
        from dc.fabrica_execucao_cli import main as cli
    if not callable(cli):raise ValueError('CLI inválida')
    if '--dry-run' in argv:return cli(argv,{},verificar)
    if not callable(runner) or not callable(autorizar):raise ValueError('runner confiável obrigatório')
    reg=registrar(handlers,lambda:executar(perfil,config,runner=runner,autorizar=autorizar,dry_run=False),verificar)
    return cli(argv,reg['handlers'],reg['verificar'])


def verificar_evidencia(raiz_evidencias,run_id,sha256):
    """Recheck manifest and collected artifacts. Not a physical certification."""
    try:
        if not isinstance(run_id,str) or not re.fullmatch('[A-Za-z0-9_-]{1,64}',run_id) or not isinstance(sha256,str) or not re.fullmatch('[0-9a-f]{64}',sha256):return False
        d=_root(_root(raiz_evidencias)/run_id)
        f,m=_file('evidencia.json',d,64*1024*1024)
        if m['sha256']!=sha256:return False
        r=json.loads(f.read_bytes())
        if r.get('run_id')!=run_id or r.get('estado')!='execucao_observada' or r.get('certificado') is not False or not isinstance(r.get('arquivos'),list) or len(r['arquivos'])<2 or len(r['arquivos'])>2002:return False
        seen=set()
        for a in r['arquivos']:
            if not isinstance(a,dict) or a['arquivo'] in seen or a['arquivo']=='evidencia.json':return False
            seen.add(a['arquivo']);_,actual=_file(a['arquivo'],d,64*1024*1024)
            if actual!=a:return False
        return True
    except (OSError,ValueError,TypeError,KeyError,AttributeError,RuntimeError):return False
