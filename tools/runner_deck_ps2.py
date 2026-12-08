"""Trusted host adapter for M10-04. Review before enabling; no automatic launch.
Host subprocesses are only SSH/SCP, with explicit arguments. The fixed remote
program is executed inside dcbuild and owns only its own sandbox process.
"""
import hashlib,inspect,json,os,re,shlex,stat,subprocess,tarfile,tempfile
from pathlib import Path,PurePosixPath
from dc import motor_ps2_identidade as identity,motor_ps2_cena as scene,motor_ps2_config as config

MAX_ARCHIVE=1536*1024*1024
MARK='DC_PS2_RESULT='
HEX64=re.compile('[0-9a-f]{64}')
REV=re.compile('[0-9a-f]{40}')
SAFE_ENV={'PS2_GS','PS2_SCALE','PS2_PCSX2GS_VSYNC','PS2_PCSX2GS_REMASTER','PS2_PCSX2GS_SERIAL','PS2_PCSX2GS_TEX','PS2_PCSX2GS_WIDE','PS2_PCSX2GS_TEX_BASE','PS2_MESH_SWAP','PS2_CUTSCENE_HD','PS2_QUEDAS','PS2_PCSX2GS_SNAP','PS2_PCSX2GS_CAS','PS2_PCSX2GS_FXAA','PS2_PCSX2GS_COR','PS2_PCSX2GS_TEX_LOG','PS2_PCSX2GS_TEX_ASYNC','PS2_FRAME_LATENCY'}
PATH_ENV={'PS2_PCSX2GS_TEX','PS2_MESH_SWAP','PS2_CUTSCENE_HD'}

def _posix(p):
    p=str(config.caminho(str(p)))
    if not re.fullmatch(r'/[A-Za-z0-9_./ -]+',p) or ':' in p:raise ValueError('raiz remota inválida')
    return p

def _hash(v):
    if not isinstance(v,str) or not HEX64.fullmatch(v):raise ValueError('SHA256 inválido')
    return v

def _session_env():
    host=os.environ.get('DC_DECK_HOST','');key=os.environ.get('DC_DECK_KEY','')
    if not re.fullmatch(r'(?:[A-Za-z0-9_][A-Za-z0-9_.-]*@)?[A-Za-z0-9][A-Za-z0-9.-]*',host):raise ValueError('DC_DECK_HOST ausente/inválido (hostname ou IPv4)')
    if '@' not in host:host='deck@'+host
    if not key or not Path(key).expanduser().is_file():raise ValueError('DC_DECK_KEY ausente/inválida')
    opts=['-i',str(Path(key).expanduser()),'-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=10','-o','ServerAliveInterval=15','-o','ServerAliveCountMax=3','-o','IdentitiesOnly=yes']
    return host,opts

def _extract(archive,dest):
    """Only known result files; no extractall, links, overwrite, or traversal."""
    if archive.stat().st_size>MAX_ARCHIVE:raise ValueError('tar excede limite')
    d=Path(dest).absolute()
    if not d.is_dir() or any(p.is_symlink() or getattr(p,'is_junction',lambda:False)() for p in (d,*d.parents)):raise ValueError('destino inseguro')
    d=d.resolve();seen=set();files=[];total=0
    with tarfile.open(archive,'r:') as t:
        members=[]
        for member in t:
            members.append(member)
            if len(members)>2100:raise ValueError('tar grande')
        for m in members:
            n=m.name
            ok=n in {'motor.log','quedas.log','frametimes.csv','identidade.json','descobertas.json','audio.wav','misses.txt'} or re.fullmatch(r'fotos/[A-Za-z0-9_.-]+\.(?:png|jpg|jpeg)',n,re.I)
            cap=1024*1024*1024 if n=='audio.wav' else 64*1024*1024
            if not ok or not m.isfile() or m.size<0 or m.size>cap or n.casefold() in seen:raise ValueError('membro tar inválido')
            seen.add(n.casefold());total+=m.size
            if total>MAX_ARCHIVE:raise ValueError('tar grande')
            p=d.joinpath(*n.split('/'))
            if d not in p.resolve().parents or any(x.is_symlink() or getattr(x,'is_junction',lambda:False)() for x in (p,*p.parents)) or p.exists():raise ValueError('destino de tar inválido')
        # A malformed archive cannot partially replace existing evidence.
        for m in members:
            p=d.joinpath(*m.name.split('/'));p.parent.mkdir(exist_ok=True)
            source=t.extractfile(m)
            with source, p.open('xb') as f:
                remain=m.size
                while remain:
                    b=source.read(min(remain,1048576))
                    if not b:raise ValueError('tar truncado')
                    f.write(b);remain-=len(b)
            files.append(m.name)
    return files

def _payload(request,cena,raiz,build,axis_revisado,recursos=None,sessao=None,condicoes=None):
    root=_posix(raiz);p=request['plano'];j=p['jogo'];rid=request['run_id']
    if j not in identity.JOGOS or not re.fullmatch('[A-Za-z0-9_-]{1,64}',rid):raise ValueError('jogo/run inválido')
    g=PurePosixPath(root)/'games'/j; b=PurePosixPath(root)/'build'/('native-'+j)/'ps2run';w=PurePosixPath(root)/'work'/'dc-runs'/rid
    if p['serial']!=identity.JOGOS[j] or p['identidade_confirmada'] is not True or p['cwd']!=root or p['disco']!=str(g/'disc.iso') or p['pasta_execucao']!=str(w):raise ValueError('plano divergente')
    _,opts,_=config.JOGOS[j]
    if p['opcoes']!=list(opts) or p['ps2run_argv']!=[str(b),'--disc',str(g/'disc.iso'),*opts,'--no-record','--game-dir',str(g),'--memcard',str(w/(j+'.ps2'))]:raise ValueError('argv divergente')
    env=p['env']
    if not isinstance(env,dict) or set(env)-SAFE_ENV or env.get('PS2_GS')!='pcsx2' or env.get('PS2_PCSX2GS_SERIAL')!=p['serial']:raise ValueError('env divergente')
    for k,v in env.items():
        if not isinstance(v,str) or not v or len(v)>1024 or any(ord(c)<32 for c in v):raise ValueError('env inválida')
        if k in PATH_ENV:
            if _posix(v)!=v or g not in PurePosixPath(v).parents:raise ValueError('recurso fora do jogo')
        elif k=='PS2_QUEDAS':
            if v!=str(w/'quedas.log'):raise ValueError('log fora do workspace')
        elif k=='PS2_PCSX2GS_SNAP':
            if v!=str(w/'fotos'):raise ValueError('fotos fora do workspace')
        elif k not in ('PS2_GS','PS2_PCSX2GS_SERIAL') and not re.fullmatch('[0-9]{1,3}',v):raise ValueError('env numérica inválida')
    if not isinstance(build,dict) or not REV.fullmatch(build.get('revisao','')):raise ValueError('revisão de build obrigatória')
    recursos={} if recursos is None else dict(recursos);sessao={} if sessao is None else dict(sessao)
    if set(recursos)-{'PS2_PCSX2GS_LIB','PS2_PCSX2GS_RES','PS2_CUTSCENE_FFMPEG','PS2_MESH_SWAP','PS2_CUTSCENE_HD'} or any(_posix(v)!=v for v in recursos.values()):raise ValueError('recursos do motor inválidos')
    if any(k in env and env[k]!=v for k,v in recursos.items()):raise ValueError('recurso conflita com plano')
    if not {'PS2_PCSX2GS_LIB','PS2_PCSX2GS_RES'}<=set(recursos):raise ValueError('informe caminhos existentes da lib GS e dos shaders (bootstrap confiável)')
    if set(sessao)-{'DISPLAY','WAYLAND_DISPLAY','XDG_RUNTIME_DIR','PULSE_SERVER','XAUTHORITY','SDL_VIDEODRIVER','SDL_AUDIODRIVER'} or any(not isinstance(v,str) or not v or len(v)>512 or any(ord(c)<32 for c in v) for v in sessao.values()):raise ValueError('sessão gráfica inválida')
    condicoes={} if condicoes is None else dict(condicoes)
    if set(condicoes)-{'tdp_w','refresh_hz','resolucao','governor','cache','alimentacao','modo','versao_steamos','instrumentacao'} or any(type(v) not in (str,int) or len(str(v))>100 or any(ord(c)<32 for c in str(v)) for v in condicoes.values()):raise ValueError('condições inválidas')
    c=scene.validar(cena);args=scene.argv(c,axis_revisado=axis_revisado)
    return dict(condicoes=condicoes,recursos=recursos,sessao=sessao,action='run',root=root,jogo=j,run_id=rid,serial=p['serial'],elf_sha256=_hash(p['elf_sha256']),build_sha256=_hash(build['sha256']),revisao=build['revisao'],env=env,options=list(opts),scene=c,scene_args=args)

class RunnerDeckPS2:
    def __init__(self,*,raiz,cena,build,axis_revisado=False,recursos=None,sessao=None,condicoes=None,transport=None):
        self.raiz=_posix(raiz);self.cena=scene.validar(cena);self.build=dict(build);self.axis_revisado=axis_revisado
        self.recursos=dict(recursos or {});self.sessao=dict(sessao or {});self.condicoes=dict(condicoes or {});self._transport=transport or subprocess.run

    def _ssh(self,data,timeout):
        host,opts=_session_env()
        # Fixed program, not arbitrary remote commands from a task or model.
        src=inspect.getsource(identity)+'\n'+_REMOTE
        cmd=shlex.join(['distrobox','enter','dcbuild','--','python3','-I','-',json.dumps(data,separators=(',',':'),ensure_ascii=True)])
        # The command string is shell-quoted, all user fields are JSON data.
        p=self._transport(['ssh','-T',*opts,host,cmd],input=src,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=timeout,check=False)
        if p.returncode!=0:raise RuntimeError('Deck recusou/preflight falhou: '+(p.stderr or '')[-1500:])
        lines=[x[len(MARK):] for x in p.stdout.splitlines() if x.startswith(MARK)]
        if len(lines)!=1:raise RuntimeError('resposta remota inválida')
        return json.loads(lines[0])

    def identificar(self,jogo,*,timeout_s=90):
        if jogo not in identity.JOGOS:raise ValueError('jogo inválido')
        return self._ssh(dict(action='identify',root=self.raiz,jogo=jogo),timeout_s)

    def __call__(self,request,*,timeout_s,destino):
        if type(timeout_s)is not int or not 1<=timeout_s<=14400 or request.get('timeout_s')!=timeout_s:raise ValueError('timeout inválido')
        data=_payload(request,self.cena,self.raiz,self.build,self.axis_revisado,self.recursos,self.sessao,self.condicoes);data['timeout_s']=timeout_s
        dest=Path(destino)
        if not dest.is_dir() or dest.name!=data['run_id'] or any(x.is_symlink() or getattr(x,'is_junction',lambda:False)() for x in (dest.absolute(),*dest.absolute().parents)) or any(dest.iterdir()):raise ValueError('destino inválido/não vazio')
        # The remote timeout covers preparation + run; the local allowance is for SSH and bounded cleanup.
        r=self._ssh(data,timeout_s+180)
        expected=str(PurePosixPath(self.raiz)/'work'/'dc-runs'/data['run_id']/'evidencias.tar')
        if r.get('archive')!=expected or type(r.get('bytes'))is not int or not 0<r['bytes']<=MAX_ARCHIVE or r.get('isolamento_confirmado') is not True or r.get('identidade_confirmada') is not True or type(r.get('timeout'))is not bool or type(r.get('returncode'))is not int:raise ValueError('runner remoto não comprovado')
        _hash(r['archive_sha256']);host,opts=_session_env()
        with tempfile.TemporaryDirectory(prefix='dc-ps2-',dir=dest) as td:
            tar=Path(td)/'evidencias.tar'
            p=self._transport(['scp','-q',*opts,host+':'+expected,str(tar)],capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=600,check=False)
            if p.returncode!=0 or not tar.is_file() or tar.stat().st_size!=r['bytes'] or identity.sha256(tar)!=r['archive_sha256']:raise RuntimeError('transferência incompleta/integridade falhou')
            files=_extract(tar,dest)
        if not {'motor.log','quedas.log','identidade.json'}<=set(files):raise ValueError('evidências obrigatórias ausentes')
        return dict(returncode=r['returncode'],timeout=r['timeout'],isolamento_confirmado=True,identidade_confirmada=True,log='motor.log',quedas='quedas.log',fotos=sorted(x for x in files if x.startswith('fotos/')),extras=sorted(set(files)-{'motor.log','quedas.log'}-{x for x in files if x.startswith('fotos/')}))

# Fixed reviewed program executed inside distrobox on the Deck. The only
# non-SSH subprocesses in this file are in this REMOTE source, not on Windows.
_REMOTE=r'''
import sys, json, time, shutil, signal, stat, tarfile, subprocess

MAX_ARCHIVE=1536*1024*1024

def safe(p,root=None,kind=None):
    p=Path(p)
    if not p.is_absolute() or any(x.is_symlink() for x in (p,*p.parents)) or p.resolve()!=p:raise ValueError('symlink/caminho não canônico')
    if root is not None and root not in p.parents:raise ValueError('fora da raiz')
    if kind=='file' and not p.is_file() or kind=='dir' and not p.is_dir():raise ValueError('arquivo/diretório ausente: '+p.name)
    return p

def hash_json(d):return hashlib.sha256(json.dumps(d,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def main(d):
    start=time.monotonic();root=safe(d['root'],kind='dir');j=d['jogo'];g=safe(root/'games'/j,root,'dir');disc_path=safe(g/'disc.iso',g,'file');binary=safe(root/'build'/('native-'+j)/'ps2run',root,'file')
    provenance=safe(binary.with_name('ps2run.provenance.json'),root);ident=disco(disc_path);ident['build_sha256']=sha256(binary)
    prov={}
    if provenance.is_file():
        if provenance.stat().st_size>65536:raise ValueError('proveniência inválida')
        prov=json.loads(provenance.read_text())
    ident['revisao']=prov.get('revisao');ident['elf_build_sha256']=prov.get('elf_sha256')
    ident['build_confirmado']=prov.get('sha256')==ident['build_sha256'] and prov.get('elf_sha256')==ident['elf_sha256'] and bool(re.fullmatch('[0-9a-f]{40}',str(ident['revisao'])))
    if d['action']=='identify':return ident
    if not ident['build_confirmado'] or any(ident[k]!=d[k] for k in ('serial','elf_sha256','build_sha256','revisao')):raise ValueError('identidade/proveniência divergente')
    timeout=d['timeout_s'];deadline=start+timeout
    def timecheck():
        if time.monotonic()>=deadline:raise TimeoutError('preparação excedeu prazo')
    bwrap=shutil.which('bwrap')
    if not bwrap:raise ValueError('bwrap indisponível; sem isolamento não executar')
    base=root/'work'/'dc-runs';safe(base);base.mkdir(parents=True,exist_ok=True);safe(base,root,'dir')
    w=base/d['run_id'];safe(w,base);w.mkdir(mode=0o700);game=w/'game';game.mkdir();
    for n in ('fotos','frames','quick','tmp','home','xdg-cache','xdg-config','xdg-data'): (w/n).mkdir()
    # Cheap mount preflight before copying/hashing large files.
    preliminary=[bwrap,'--die-with-parent','--unshare-pid','--unshare-net','--ro-bind','/','/','--dev','/dev','--proc','/proc','--bind',str(w),str(w)]
    check0='import os,sys; assert os.statvfs(sys.argv[1]).f_flag & os.ST_RDONLY; assert not os.statvfs(sys.argv[2]).f_flag & os.ST_RDONLY'
    subprocess.run([*preliminary,'--',sys.executable,'-I','-c',check0,str(g),str(w)],check=True,timeout=min(30,max(1,deadline-time.monotonic())),capture_output=True)
    # Snapshot all inputs. Large, explicitly immutable resources stay on source via the read-only mount.
    ro={'disc.iso','tex_hd','cutscenes_hd'}
    for k in ('PS2_PCSX2GS_TEX','PS2_MESH_SWAP','PS2_CUTSCENE_HD'):
        if k in d['env']:
            p=safe(d['env'][k],g)
            if p.exists():
                top=p.relative_to(g).parts[0]
                if top in {'overlays','ee-live','vu1-live','vu0','vu1','entries.txt',j+'.ps2','switches.txt'}:raise ValueError('recurso colide com dados mutáveis')
                ro.add(top)
            elif k!='PS2_PCSX2GS_TEX':raise ValueError('recurso opcional ausente')
    snapshot={};copied=0;count=0
    def visit(src,dst,copy):
        nonlocal copied,count
        timecheck();safe(src,g);st=src.stat();count+=1
        if count>100000:raise ValueError('árvore grande')
        if stat.S_ISDIR(st.st_mode):
            if copy:dst.mkdir()
            for q in sorted(src.iterdir()):visit(q,dst/q.name,copy)
        elif stat.S_ISREG(st.st_mode):
            if copy:
                copied+=st.st_size
                if copied>20*1024**3 or shutil.disk_usage(w).free<st.st_size+2*1024**3:raise ValueError('espaço insuficiente para cópia mutável')
            h=hashlib.sha256()
            with src.open('rb') as f:
                out=dst.open('xb') if copy else None
                try:
                    for b in iter(lambda:f.read(1048576),b''):
                        timecheck();h.update(b)
                        if out:out.write(b)
                finally:
                    if out:out.close()
            end=src.stat()
            if (st.st_size,st.st_mtime_ns,st.st_ino)!=(end.st_size,end.st_mtime_ns,end.st_ino):raise ValueError('origem mudou durante snapshot')
            snapshot[str(src.relative_to(g))]=h.hexdigest()
            if copy:dst.chmod((st.st_mode&0o777)|0o600)
        else:raise ValueError('arquivo especial não permitido')
    for src in sorted(g.iterdir()):
        visit(src,game/src.name,src.name not in ro)
        if src.name in ro:(game/src.name).symlink_to(src,target_is_directory=src.is_dir())
    card=safe(game/(j+'.ps2'),game,'file');state=safe(game/d['scene']['state'],game,'file');replay=safe(game/d['scene']['replay'],game,'file')
    # Files inside readonly resource dirs cannot be used as mutable scene inputs.
    before=dict(snapshot);ident.update(jogo=j,run_id=d['run_id'],cena=d['scene']['cena'],roteiro=d['scene'],frames=d['scene']['frames'],rtc=d['scene']['rtc'],aquecimento=d['scene']['aquecimento'],snapshot_sha256=hash_json(snapshot),disc_sha256=snapshot['disc.iso'],state_sha256=sha256(state),replay_sha256=sha256(replay),memcard_sha256=sha256(card),motor='ps2run',certificado=False)
    # No inherited PS2_* values. Keep display/audio session values only; no host home writes.
    env={k:v for k,v in os.environ.items() if k in ('PATH','LANG','LC_ALL','DISPLAY','WAYLAND_DISPLAY','XDG_RUNTIME_DIR','PULSE_SERVER','DBUS_SESSION_BUS_ADDRESS','LD_LIBRARY_PATH','SDL_VIDEODRIVER','SDL_AUDIODRIVER','XAUTHORITY')}
    env.update(d['sessao']);env.update(d['env']);env.update(d['recursos']);env.update(HOME=str(w/'home'),TMPDIR=str(w/'tmp'),XDG_CACHE_HOME=str(w/'xdg-cache'),XDG_CONFIG_HOME=str(w/'xdg-config'),XDG_DATA_HOME=str(w/'xdg-data'),PS2_QUEDAS=str(w/'quedas.log'),PS2_FRAMETIMES=str(w/'frametimes.csv'),PS2_PCSX2GS_SNAP=str(w/'fotos'),PS2_EE_LIVE=str(game/'ee-live'),PS2_VU_LIVE=str(game/'vu1-live'))
    # PS2 switches are read from quick-dir, which is new and empty. Preserve any
    # original game-dir switches in the copy; do not inherit unreviewed settings.
    # Periodic photos alter performance; only explicit --frame-at captures in benchmark.
    env.pop('PS2_PCSX2GS_SNAP',None)
    if d['scene']['audio']:env['PS2_DUMP_AUDIO']=str(w/'audio.wav')
    if d['scene']['trace_adma']:env['PS2_TRACE_ADMA']='2'
    args=list(d['scene_args'])
    for opt,path in [('--load-state',state),('--replay',replay)]:args[args.index(opt)+1]=str(path)
    command=[str(binary),'--disc',str(disc_path),*d['options'],'--no-record','--game-dir',str(game),'--memcard',str(card),'--misses',str(w/'misses.txt'),'--quick-dir',str(w/'quick'),'--frames-dir',str(w/'frames'),*args]
    # Root and original mounts read-only; only workspace is writable. No device blanket bind.
    sandbox=[bwrap,'--die-with-parent','--unshare-pid','--unshare-net','--ro-bind','/','/','--dev','/dev','--proc','/proc','--bind',str(w),str(w),'--chdir',str(root)]
    for dev in ('/dev/dri','/dev/snd','/dev/input'):
        if Path(dev).is_dir():sandbox+=['--dev-bind',dev,dev]
    # All original game files and explicitly approved engine resources must be read-only.
    originals=[str(g),str(binary),str(disc_path),str(provenance),*[str(g/k) for k in snapshot]]
    resource_hashes={}
    for k,path in d['recursos'].items():
        p=safe(path,kind='dir' if k in ('PS2_PCSX2GS_RES','PS2_MESH_SWAP','PS2_CUTSCENE_HD') else 'file')
        originals.append(str(p))
        if p.is_dir():
            entries={}
            for q in sorted(p.rglob('*')):
                timecheck();safe(q,p)
                if q.is_file():
                    if len(entries)>=100000:raise ValueError('recursos GS demais')
                    entries[str(q.relative_to(p))]=sha256(q);originals.append(str(q))
                elif not q.is_dir():raise ValueError('recurso especial')
            resource_hashes[k]=hash_json(entries)
        else:resource_hashes[k]=sha256(p)
    ident['recursos_sha256']=resource_hashes
    (w/'readonly.json').write_text(json.dumps(originals))
    # Verify effective mount flags in precisely the same sandbox used to launch.
    check='import os,sys,json,hashlib; w=sys.argv[1]; paths=json.load(open(w+"/readonly.json")); assert all(os.statvfs(p).f_flag & os.ST_RDONLY for p in paths); assert not os.statvfs(w).f_flag & os.ST_RDONLY; h=hashlib.sha256(); f=open(sys.argv[2],"rb"); [h.update(b) for b in iter(lambda:f.read(1048576),b"")]; f.close(); assert h.hexdigest()==sys.argv[3]'
    probe=check+'; os.execv(sys.argv[4],sys.argv[4:])'
    timecheck();subprocess.run([*sandbox,'--',sys.executable,'-I','-c',check,str(w),str(binary),d['build_sha256']],env=env,check=True,timeout=min(60,max(1,deadline-time.monotonic())),capture_output=True)
    # Record exact comparable configuration (exclude per-run workspace paths).
    ident['config_sha256']=hash_json(dict(env={k:v for k,v in d['env'].items() if k not in ('PS2_QUEDAS','PS2_PCSX2GS_SNAP')},options=d['options'],scene=d['scene'],instrumentacao='frametimes+quedas; fotos somente frame_at',recursos=d['recursos'],recursos_sha256=resource_hashes,sessao=d['sessao']))
    # Hardware/session metadata from actual Deck, not a certification.
    def readsmall(p):
        try:return Path(p).read_text()[:4096].strip()
        except OSError:return None
    hardware=dict(modelo=readsmall('/sys/class/dmi/id/product_name'),kernel=os.uname().release,governor=readsmall('/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor'),power=readsmall('/sys/class/power_supply/AC/online'))
    ident['condicoes']=d['condicoes'];ident['condicoes_sha256']=hash_json(d['condicoes']);ident['ambiente']=hardware;ident['ambiente_sha256']=hash_json(dict(hardware=hardware,condicoes=d['condicoes']));ident['deck_modelo_observado']=hardware['modelo'] in ('Jupiter','Galileo')
    (w/'quedas.log').touch(exist_ok=False)
    timecheck();timed=False
    with (w/'motor.log').open('xb') as log:
        # Exec only trusted binary; no shell. PID is process just launched, never a pre-existing PID.
        p=subprocess.Popen([*sandbox,'--',sys.executable,'-I','-c',probe,str(w),str(binary),d['build_sha256'],*command],env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        try:
            (w/'pidfile').write_text(str(p.pid))
            try:rc=p.wait(timeout=max(.01,deadline-time.monotonic()))
            except subprocess.TimeoutExpired:
                timed=True
                if p.poll() is None:os.killpg(p.pid,signal.SIGTERM)
                try:rc=p.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    if p.poll() is None:os.killpg(p.pid,signal.SIGKILL)
                    rc=p.wait(timeout=10)
        finally:
            if p.poll() is None:
                os.killpg(p.pid,signal.SIGKILL);p.wait()
            (w/'pidfile').unlink(missing_ok=True)
    # Preserve discoveries locally; never merge automatically. Hash only mutable outputs (not ISO or read-only symlinks).
    changes=[];after=set()
    for p in sorted(game.rglob('*')):
        if p.is_symlink() or not p.is_file() or any(x.is_symlink() for x in p.parents):continue
        rel=str(p.relative_to(game))
        if rel.split('/')[0] in ro:continue
        after.add(rel);h=sha256(p)
        if before.get(rel)!=h:changes.append(dict(arquivo=rel,antes=before.get(rel),depois=h))
    for rel in sorted(set(before)-after):
        if rel.split('/')[0] not in ro:changes.append(dict(arquivo=rel,antes=before[rel],depois=None))
    (w/'descobertas.json').write_text(json.dumps(dict(arquivos=changes,mesclado=False,workspace=str(game)),ensure_ascii=False))
    ident['returncode']=rc;ident['timeout']=timed;ident['isolamento_confirmado']=True
    (w/'identidade.json').write_text(json.dumps(ident,ensure_ascii=False))
    # No game binaries or snapshots of saves in archive; only evidence (audio/images local to owner).
    files=[]
    for n in ('motor.log','quedas.log','frametimes.csv','identidade.json','descobertas.json','audio.wav','misses.txt'):
        p=w/n
        if p.exists():files.append((p,n))
    for directory in ('fotos','frames'):
        for p in sorted((w/directory).rglob('*')):
            if p.suffix.lower() in ('.png','.jpg','.jpeg') and p.is_file():files.append((p,'fotos/'+directory+'-'+p.name))
    total=0;names=set();archive=w/'evidencias.tar'
    with tarfile.open(archive,'x:') as t:
        for p,n in files:
            safe(p,w,'file');sz=p.stat().st_size;total+=sz
            if n.casefold() in names or sz>(1024**3 if n=='audio.wav' else 64*1024**2) or total>MAX_ARCHIVE-1024**2:raise ValueError('evidências excedem limite')
            names.add(n.casefold());t.add(p,arcname=n,recursive=False)
    return dict(archive=str(archive),bytes=archive.stat().st_size,archive_sha256=sha256(archive),returncode=rc,timeout=timed,isolamento_confirmado=True,identidade_confirmada=True)

try:
    print('DC_PS2_RESULT='+json.dumps(main(json.loads(sys.argv[1])),ensure_ascii=True))
except Exception as e:
    print(type(e).__name__+': '+str(e),file=sys.stderr);sys.exit(2)
'''
