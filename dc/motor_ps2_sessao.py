"""Extension of published M10 handler. Manifest binds all additional evidence."""
import json,hashlib,re
from pathlib import Path
from dc import motor_ps2_handler as m10,motor_ps2_cena as cena_api,motor_ps2_frametimes as ft,motor_ps2_diagnostico as diag,motor_ps2_telemetria as tel,motor_ps2_quedas as quedas


def _sha(s):return isinstance(s,str) and re.fullmatch('[0-9a-f]{64}',s) is not None

def _json(x):return (json.dumps(x,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n').encode('utf8')

def _root(p):
    p=Path(p).absolute()
    if not p.is_dir() or any(x.is_symlink() or getattr(x,'is_junction',lambda:False)() for x in (p,*p.parents)):raise ValueError('raiz inválida')
    return p.resolve()

def _artifact(d,n):
    if n not in {'motor.log','quedas.log','frametimes.csv','identidade.json','descobertas.json','audio.wav','misses.txt','evidencia.json'} and not re.fullmatch(r'fotos/[A-Za-z0-9_.-]+\.(?:png|jpg|jpeg)',n,re.I):raise ValueError('artefato inválido')
    p=d/n;cap=1024**3 if n=='audio.wav' else 64*1024**2
    if not p.is_file() or d not in p.resolve().parents or any(x.is_symlink() or getattr(x,'is_junction',lambda:False)() for x in (p,*p.parents)) or p.stat().st_size>cap:raise ValueError('artefato inválido')
    h=hashlib.sha256();size=0
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1048576),b''):
            size+=len(b)
            if size>cap:raise ValueError('limite')
            h.update(b)
    return dict(arquivo=n,bytes=size,sha256=h.hexdigest())

def executar(perfil,config,*,cena,build,runner=None,autorizar=None,confirmar_deck=False,dry_run=True):
    c=cena_api.validar(cena)
    if type(confirmar_deck)is not bool or type(dry_run)is not bool or not isinstance(build,dict) or not _sha(build.get('sha256')) or not isinstance(build.get('revisao'),str) or not re.fullmatch('[0-9a-f]{40}',build['revisao']):raise ValueError('config/proveniência inválida')
    if dry_run:return dict(estado='planejado',motor=m10.executar(perfil,config,dry_run=True),cena=c,build=build,certificado=False)
    if not callable(runner) or not callable(autorizar):raise ValueError('runner/autorização obrigatórios')
    holder={}
    def r(request,*,timeout_s,destino):
        x=runner(request,timeout_s=timeout_s,destino=destino);holder.update(x);return x
    def a(req):return autorizar(dict(request=req,cena=c,build=build,confirmacao_fisica=confirmar_deck)) is True
    result=m10.executar(perfil,config,runner=r,autorizar=a,dry_run=False)
    base=_root(config['raiz_evidencias']);d=_root(base/config['run_id'])
    if not m10.verificar_evidencia(base,config['run_id'],result['sha256']):raise ValueError('manifesto M10 inválido')
    extras=holder.get('extras');names={'identidade.json','descobertas.json','frametimes.csv'}
    if not isinstance(extras,list) or len(set(extras))!=len(extras) or not names<=set(extras) or set(extras)-names-{'audio.wav','misses.txt'}:raise ValueError('extras ausentes/inválidos')
    if c['audio'] and 'audio.wav' not in extras:raise ValueError('WAV solicitado ausente')
    meta={n:_artifact(d,n) for n in extras}
    if meta['identidade.json']['bytes']>65536:raise ValueError('identidade grande')
    ident=json.loads((d/'identidade.json').read_bytes())
    for k,v in dict(run_id=config['run_id'],jogo=perfil['jogo'],elf_sha256=perfil['elf_sha256'],build_sha256=build['sha256'],revisao=build['revisao'],roteiro=c,cena=c['cena'],frames=c['frames'],rtc=c['rtc'],aquecimento=c['aquecimento'],motor='ps2run',certificado=False,isolamento_confirmado=True,build_confirmado=True,returncode=0,timeout=False).items():
        if ident.get(k)!=v:raise ValueError('identidade divergente: '+k)
    for k in ('state_sha256','replay_sha256','memcard_sha256','snapshot_sha256','disc_sha256','config_sha256','ambiente_sha256','condicoes_sha256'):
        if not _sha(ident.get(k)):raise ValueError('proveniência incompleta: '+k)
    amostras=ft.ler(d/'frametimes.csv',aquecimento=c['aquecimento'])
    if not amostras:raise ValueError('sem frametimes úteis')
    med=ft.resumir(amostras,dict(deck_fisico=confirmar_deck and ident.get('deck_modelo_observado') is True,cena=c['cena'],build_sha256=build['sha256']))
    esperado=c['frames']-max(1,c['aquecimento'])
    if confirmar_deck and not {'tdp_w','refresh_hz','resolucao','cache','alimentacao','modo','versao_steamos','instrumentacao'}<=set(ident.get('condicoes',{})):
        med['gate']=dict(estado='inconclusivo',faltam=['condicoes_fisicas_incompletas'])
    if len(amostras)!=esperado or amostras[-1]['quadro']!=c['frames']:
        med['gate']=dict(estado='inconclusivo',faltam=['confirmar_correspondencia_frames_vsync'])
    q=quedas.ler(d/'quedas.log');diagn=diag.analisar(amostras,q['trechos'],cena=c['cena'],gate=med['gate']['estado'])
    with (d/'motor.log').open(encoding='utf-8',errors='replace') as f:pad=tel.controle(f,c['expect'])
    with (d/'motor.log').open(encoding='utf-8',errors='replace') as f:ad=tel.adma(f)
    aud=None
    if c['audio']:
        dur=ad['duracoes_spu2'][-1]['emulado_s'] if len(ad['duracoes_spu2'])==1 and ad['duracoes_spu2'][0]['emulado_s']>0 else None
        aud=tel.audio(d/'audio.wav',duracao_esperada_s=dur)
    files=[_artifact(d,'evidencia.json'),*meta.values()]
    if any(_artifact(d,x['arquivo'])!=x for x in files) or not m10.verificar_evidencia(base,config['run_id'],result['sha256']):raise ValueError('evidência alterada')
    report=dict(ident,estado='execucao_observada',**med,diagnostico=diagn,controle=pad,adma=ad,audio=aud,arquivos=files,m10_sha256=result['sha256'])
    b=_json(report)
    if len(b)>64*1024**2:raise ValueError('relatório grande')
    with (d/'sessao.json').open('xb') as f:f.write(b)
    return dict(report,sha256=hashlib.sha256(b).hexdigest(),manifesto=str(d/'sessao.json'))

def verificar(raiz,run_id,sha256):
    try:
        if not _sha(sha256) or not isinstance(run_id,str) or not re.fullmatch('[A-Za-z0-9_-]{1,64}',run_id):return False
        base=_root(raiz);d=_root(base/run_id);p=d/'sessao.json'
        if p.is_symlink() or not p.is_file() or p.stat().st_size>64*1024**2:return False
        b=p.read_bytes();r=json.loads(b)
        if hashlib.sha256(b).hexdigest()!=sha256 or r.get('run_id')!=run_id or r.get('estado')!='execucao_observada' or r.get('certificado') is not False:return False
        names=[x['arquivo'] for x in r['arquivos']]
        return {'identidade.json','evidencia.json','descobertas.json','frametimes.csv'}<=set(names) and len(set(names))==len(names) and all(_artifact(d,x['arquivo'])==x for x in r['arquivos']) and m10.verificar_evidencia(base,run_id,r['m10_sha256'])
    except (OSError,TypeError,ValueError,KeyError,AttributeError,RuntimeError):return False

def registrar(handlers,verificar_legado,*,perfil,config,cena,build,runner,autorizar,confirmar_deck=False):
    """Use the already-published registry; motor step is explicit in caller plan."""
    def v(k,s):
        if k=='motor_ps2':return verificar(config['raiz_evidencias'],config['run_id'],s)
        return verificar_legado(k,s)
    def motor():return executar(perfil,config,cena=cena,build=build,runner=runner,autorizar=autorizar,confirmar_deck=confirmar_deck,dry_run=False)
    return m10.registrar(handlers,motor,v)


def inserir_etapa(plano,*,cena,build,run_id):
    """Return independent plan with explicit motor dependency before gate_deck."""
    import copy
    p=copy.deepcopy(plano);et=p['etapas'];ids=[e['id'] for e in et]
    if len(set(ids))!=len(ids) or 'motor_ps2' in ids or 'gate_deck' not in ids or 'port_plano' not in ids or ids.index('port_plano')>=ids.index('gate_deck'):raise ValueError('plano incompatível')
    i=ids.index('gate_deck');g=et[i];deps=list(dict.fromkeys([*g['depende'],'port_plano']))
    f=hashlib.sha256(_json(dict(cena=cena_api.validar(cena),build=build,run_id=run_id))).hexdigest()
    et.insert(i,dict(id='motor_ps2',depende=deps,fingerprint=f));g['depende']=['motor_ps2']
    return p


def executar_tres(perfil,config,*,cena,build,runner_factory,autorizar,confirmar_deck=False,dry_run=True):
    from dc.motor_ps2_comparar import comparar
    c=cena_api.validar(cena);plan=cena_api.repeticoes(c,config['run_id'])
    if dry_run:return dict(estado='planejado',execucoes=[executar(perfil,dict(config,run_id=p['run_id']),cena=c,build=build,dry_run=True) for p in plan],certificado=False)
    if not callable(runner_factory) or not callable(autorizar):raise ValueError('runner/autorização obrigatórios')
    base=_root(config['raiz_evidencias']);nome=config['run_id']+'-comparacao.json'
    if (base/nome).exists() or (base/nome).is_symlink():raise ValueError('comparação existente')
    resultados=[]
    for p in plan:
        cfg=dict(config,run_id=p['run_id']);runner=runner_factory(c,build)
        resultados.append(executar(perfil,cfg,cena=c,build=build,runner=runner,autorizar=autorizar,confirmar_deck=confirmar_deck,dry_run=False))
    report=dict(estado='execucao_observada',run_id=config['run_id'],comparacao=comparar(resultados),execucoes=[dict(run_id=r['run_id'],sha256=r['sha256']) for r in resultados],certificado=False)
    b=_json(report)
    with (base/nome).open('xb') as f:f.write(b)
    return dict(report,sha256=hashlib.sha256(b).hexdigest(),manifesto=str(base/nome))


def verificar_tres(raiz,prefixo,sha256,*,exigir_gate=False):
    try:
        if not _sha(sha256) or not isinstance(prefixo,str) or not re.fullmatch('[A-Za-z0-9_-]{1,60}',prefixo):return False
        base=_root(raiz);p=base/(prefixo+'-comparacao.json')
        if p.is_symlink() or not p.is_file() or p.stat().st_size>1024*1024:return False
        b=p.read_bytes();r=json.loads(b)
        if hashlib.sha256(b).hexdigest()!=sha256 or r.get('run_id')!=prefixo or r.get('estado')!='execucao_observada' or r.get('certificado') is not False:return False
        x=r['execucoes']
        if [v['run_id'] for v in x]!=[f'{prefixo}-{i}' for i in range(1,4)] or not all(verificar(base,v['run_id'],v['sha256']) for v in x):return False
        from dc.motor_ps2_comparar import comparar
        runs=[json.loads((base/v['run_id']/'sessao.json').read_bytes()) for v in x]
        real=comparar(runs)
        return real==r['comparacao'] and (not exigir_gate or real['estado']=='tres_cenas_aprovadas')
    except (OSError,ValueError,KeyError,TypeError,AttributeError,RuntimeError):return False


def registrar_triplo(handlers,verificar_legado,*,perfil,config,cena,build,runner_factory,autorizar,confirmar_deck=False,usar_gate_triplo=False):
    """Opt-in factory registry: motor step executes three runs; gate uses their verified comparison."""
    if type(usar_gate_triplo)is not bool or not callable(verificar_legado):raise ValueError('registro inválido')
    h=dict(handlers);base=config['raiz_evidencias'];prefix=config['run_id']
    def v(k,s):
        if k=='motor_ps2' or (k=='gate_deck' and usar_gate_triplo):return verificar_tres(base,prefix,s,exigir_gate=k=='gate_deck')
        return verificar_legado(k,s)
    def motor():return executar_tres(perfil,config,cena=cena,build=build,runner_factory=runner_factory,autorizar=autorizar,confirmar_deck=confirmar_deck,dry_run=False)
    if usar_gate_triplo:
        def gate():
            p=_root(base)/(prefix+'-comparacao.json')
            if p.is_symlink() or not p.is_file() or p.stat().st_size>1024*1024:raise ValueError('comparação ausente')
            sha=hashlib.sha256(p.read_bytes()).hexdigest()
            if not v('gate_deck',sha):raise ValueError('três cenas não aprovadas')
            return sha
        h['gate_deck']=gate
    return m10.registrar(h,motor,v)
