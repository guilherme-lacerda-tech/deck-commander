"""Separate, explicit approval for preparing a scene; never benchmark/certify.
Functions also run on the remote Deck, with no local side effects at import.
"""
import hashlib,json,os,re,time,stat
from pathlib import Path,PurePosixPath


def validar_preparo(p):
    if not isinstance(p,dict) or set(p)!={'cena','boot_frames','save_frame','record_frames','rtc','pad_boot','pad_boot_sha256','pad_record','pad_record_sha256'}:raise ValueError('preparação inválida')
    if not isinstance(p['cena'],str) or not re.fullmatch('[A-Za-z0-9_-]{1,64}',p['cena']):raise ValueError('cena inválida')
    for k in ('boot_frames','save_frame','record_frames','rtc'):
        if type(p[k]) is not int or not 1<=p[k]<=(4102444800 if k=='rtc' else 216000):raise ValueError('frames/rtc inválidos')
    if p['save_frame']>=p['boot_frames']:raise ValueError('save deve anteceder fim do boot')
    for k in ('pad_boot','pad_record'):
        v=p[k]
        if not isinstance(v,str) or not re.fullmatch(r'/[A-Za-z0-9_./ -]+\.pad',v) or '..' in PurePosixPath(v).parts:raise ValueError('script pad inválido')
        if not re.fullmatch('[0-9a-f]{64}',p[k+'_sha256']):raise ValueError('hash pad inválido')
    return dict(p)


def autorizar_preparo(arquivo,request,build,p,*,agora=None):
    f=Path(arquivo)
    if any(x.is_symlink() or getattr(x,'is_junction',lambda:False)() for x in (f.absolute(),*f.absolute().parents)) or not f.is_file() or f.stat().st_size>4096:raise ValueError('autorização preparação ausente')
    a=json.loads(f.read_text(encoding='utf-8')); agora=time.time() if agora is None else agora
    expected=dict(modo='preparacao',jogo=request['plano']['jogo'],build_sha256=build['sha256'],run_id=request['run_id'],preparo_sha256=hashlib.sha256(json.dumps(p,sort_keys=True,separators=(',',':')).encode()).hexdigest(),autorizar=True)
    if set(a)!=set(expected)|{'expira_epoch'} or any(a.get(k)!=v for k,v in expected.items()) or a.get('autorizar') is not True or type(a['expira_epoch'])is not int or not agora<a['expira_epoch']:raise ValueError('autorização preparação divergente/expirada')
    return True


# Gramática real de PS2_PAD_SCRIPT (host/window.cpp, load_pad_script, revisão 06587a273a862e72afd78bb0fe2ae54c69453b91):
#   <frame> plug|unplug <n>   n de 0 a 3
#   <frame> button <n> <nome SDL> <quadros>
#   <frame> axis <n> <eixo SDL> <valor> <quadros>   leftx/lefty/rightx/righty -32768..32767 (0 = centro, negativo = esquerda/cima);
#                                                   lefttrigger/righttrigger 0..32767
# Nomes vêm de SDL_GameControllerGet{Button,Axis}FromString; o motor descarta (só avisa) linha com nome inválido,
# por isso aqui a recusa é explícita. Sem sinal +/- em nomes, sem comandos extras.
PAD_BOTOES=('a','b','x','y','back','guide','start','leftstick','rightstick','leftshoulder','rightshoulder','dpup','dpdown','dpleft','dpright')
PAD_EIXOS={'leftx':(-32768,32767),'lefty':(-32768,32767),'rightx':(-32768,32767),'righty':(-32768,32767),'lefttrigger':(0,32767),'righttrigger':(0,32767)}


def _inteiro(t):
    return t.isdigit() or (t[:1]=='-' and t[1:].isdigit())


def pad_bytes(raw,frames):
    if len(raw)>65536:raise ValueError('pad grande')
    try:text=raw.decode('ascii')
    except UnicodeError as e:raise ValueError('pad inválido') from e
    events=0
    for line in text.splitlines():
        x=line.partition('#')[0].split()
        if not x:continue
        if not x[0].isdigit() or not 0<=int(x[0])<frames:raise ValueError('frame pad inválido')
        if len(x)<3 or x[2] not in ('0','1','2','3'):raise ValueError('gramática pad fora do escopo')
        dur=lambda t:t.isdigit() and 1<=int(t)<=frames-int(x[0])
        if len(x)==3 and x[1] in ('plug','unplug'):pass
        elif len(x)==5 and x[1]=='button' and x[3] in PAD_BOTOES and dur(x[4]):pass
        elif len(x)==6 and x[1]=='axis' and x[3] in PAD_EIXOS and _inteiro(x[4]) and PAD_EIXOS[x[3]][0]<=int(x[4])<=PAD_EIXOS[x[3]][1] and dur(x[5]):pass
        else:raise ValueError('gramática pad fora do escopo')
        events+=1
    if not events:raise ValueError('pad vazio')
    return raw


def arquivo_preparo(p):
    p=Path(p)
    if any(x.is_symlink() for x in (p,*p.parents)) or not p.is_file() or not 0<p.stat().st_size<=1024**3:raise ValueError('artefato preparação ausente/inválido')
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1048576),b''):h.update(b)
    return dict(bytes=p.stat().st_size,sha256=h.hexdigest())


def promover(workspace,game,cena,*,autorizado=False,aceitar_motor_direto=False,validar_script=None,jogo='gow1'):
    """Local-only explicit promotion, only after successful direct engine replay.
    Do not invoke automatically; callers must review scenario identity & script replay.py contract.
    Atomic exclusive files; never overwrite a state or input.
    """
    if jogo not in ('gow1','gow2','dmc3','sotc') or autorizado is not True or not re.fullmatch('[A-Za-z0-9_-]{1,64}',cena):raise ValueError('promoção não autorizada')
    w=Path(workspace);g=Path(game)
    if any(not p.is_absolute() or p.resolve()!=p or not p.is_dir() for p in (w,g)):raise ValueError('raízes inválidas')
    # Preparation output must correspond to the known game root of this run.
    if len(w.parents)<3 or w.parent.name!='dc-runs' or w.parent.parent.name!='work' or g!=w.parent.parent.parent/'games'/jogo:raise ValueError('origem/destino divergentes')
    report=w/'preparacao.json'
    if report.is_symlink() or not report.is_file() or report.stat().st_size>65536:raise ValueError('relatório inválido')
    r=json.loads(report.read_text()); names=[cena+'.state',cena+'.inputs']
    if r.get('jogo')!=jogo or r.get('cena')!=cena or r.get('validacao_motor')!=0 or r.get('isolamento_confirmado') is not True or set(r.get('artefatos',{}))!=set(names):raise ValueError('replay não validado')
    sources=[w/'preparo'/n for n in names]
    if any(arquivo_preparo(p)!=r['artefatos'][p.name] for p in sources):raise ValueError('artefato alterado')
    if validar_script is not None:
        # Only a trusted Deck-side adapter, reviewed against the installed scripts/replay.py.
        if not callable(validar_script) or type((rc:=validar_script(w,sources[0],sources[1],r)))is not int or rc!=0:raise ValueError('script de replay não aprovou')
    elif aceitar_motor_direto is not True:raise ValueError('validar scripts/replay.py ou aprovar explicitamente o replay direto')
    if any(arquivo_preparo(p)!=r['artefatos'][p.name] for p in sources):raise ValueError('artefato alterado após validação')
    d=g/'cenas'
    if d.is_symlink() or d.exists() and not d.is_dir():raise ValueError('destino inválido')
    targets=[d/n for n in names]
    if any(p.exists() or p.is_symlink() for p in targets):raise FileExistsError('cena já existe')
    d.mkdir(exist_ok=True); made=[]
    try:
        for src,dst in zip(sources,targets):
            h=hashlib.sha256()
            with src.open('rb') as f,dst.open('xb') as out:
                made.append(dst)
                for chunk in iter(lambda:f.read(1048576),b''):out.write(chunk);h.update(chunk)
                out.flush();os.fsync(out.fileno())
            if h.hexdigest()!=r['artefatos'][src.name]['sha256']:raise ValueError('origem mudou')
    except BaseException:
        for p in made:p.unlink(missing_ok=True)
        raise
    return {p.name:arquivo_preparo(p) for p in targets}
