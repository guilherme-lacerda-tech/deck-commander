"""Host bwrap backend. No installation, podman socket, or nested distrobox.
Requires an operator-approved existing, readable dcbuild rootfs. No game launch
until the probe in the exact sandbox has passed. This module is also embedded
in the remote runner (stdlib only).
"""
import os, stat, re
from pathlib import Path


def raiz_container(p):
    p=Path(p)
    if not p.is_absolute() or p.resolve()!=p or p==Path('/') or not p.is_dir():raise ValueError('rootfs não canônico/inacessível')
    if not (p/'usr/bin/python3').is_file() or not (p/'usr/lib').is_dir():raise ValueError('rootfs incompleto ou inacessível')
    # python symlink must resolve inside rootfs, not on the host. Common
    # relative python3 -> python3.x links are fine; absolute links are resolved by sandbox.
    return p


def uid_externo(uid=None, uid_map=None):
    """Translate current UID through the immediate parent user namespace.
    For podman unshare this is the host UID. Reject nested/root identity rather
    than guessing; the real session path must match that mapped identity.
    """
    uid=os.getuid() if uid is None else uid
    if type(uid) is not int or uid<0:raise ValueError('uid inválido')
    if uid_map is None:uid_map=Path('/proc/self/uid_map').read_text()
    matches=[]
    for line in uid_map.splitlines():
        try:a,b,n=map(int,line.split())
        except ValueError as e:raise ValueError('uid_map inválido') from e
        if min(a,b)<0 or n<=0:raise ValueError('uid_map inválido')
        if a<=uid<a+n:matches.append(b+uid-a)
    if len(matches)!=1 or not 0<matches[0]<4294967295:raise ValueError('UID externo não comprovado/não privilegiado')
    return matches[0]


def validar_sessao(session):
    if not isinstance(session,dict):raise ValueError('sessão inválida')
    if set(session)-{'DISPLAY','WAYLAND_DISPLAY','XDG_RUNTIME_DIR','PULSE_SERVER','XAUTHORITY','SDL_VIDEODRIVER','SDL_AUDIODRIVER'}:raise ValueError('sessão inválida')
    if any(not isinstance(v,str) or not v or len(v)>512 or any(ord(c)<32 for c in v) for v in session.values()):raise ValueError('sessão inválida')
    r=session.get('XDG_RUNTIME_DIR');wayland=session.get('WAYLAND_DISPLAY');pulse=session.get('PULSE_SERVER');display=session.get('DISPLAY')
    if r:
        if r!=f'/run/user/{uid_externo()}':raise ValueError('XDG_RUNTIME_DIR inválido')
        p=Path(r);st=p.lstat()
        if not stat.S_ISDIR(st.st_mode) or p.resolve()!=p or st.st_uid!=os.getuid():raise ValueError('runtime não pertence ao usuário mapeado')
    if wayland and (not r or not re.fullmatch(r'wayland-\d+',wayland)):raise ValueError('Wayland inválido')
    if pulse and (not r or pulse!='unix:'+r+'/pulse/native'):raise ValueError('Pulse remoto não permitido')
    if display and not re.fullmatch(r':\d+(?:\.\d+)?',display):raise ValueError('DISPLAY não local')
    return dict(session)


def sandbox_argv(bwrap,root,w,*,rootfs=None,disc=None,home=None,session=None,devices=True,readonly=()):
    """Mount approved sources at their original paths; caller supplies exact file list."""
    root=Path(root); w=Path(w); session=validar_sessao(session or {})
    base=[str(bwrap),'--die-with-parent','--unshare-pid','--unshare-net','--unshare-ipc','--unshare-uts','--cap-drop','ALL']
    if rootfs is None:
        base+=['--ro-bind','/','/']
        if disc is not None:base+=['--ro-bind',str(disc),str(disc)]
    else:
        fs=raiz_container(rootfs); home=Path(home or '/home/deck')
        if not home.is_dir() or home.resolve()!=home or home not in root.parents or fs==home or fs in home.parents:raise ValueError('home ou rootfs inválido')
        if fs==w or w in fs.parents:raise ValueError('rootfs dentro de workspace')
        # Container rootfs has no /home/deck nor /run/media: bwrap cannot create mount points on a read-only '/'.
        # Put an in-memory tmpfs only on the missing top-level roots, bind into it, then remount it read-only.
        tops=sorted({'/'+Path(t).parts[1] for t in (root,disc,*readonly,*([] if not session.get('XDG_RUNTIME_DIR') else [session['XDG_RUNTIME_DIR']])) if t is not None and len(Path(t).parts)>1})
        for t in tops:
            if t in ('/dev','/proc','/usr','/etc','/lib','/lib64','/bin','/sbin'):raise ValueError('raiz de montagem proibida: '+t)
        base+=['--ro-bind',str(fs),'/']
        if session.get('DISPLAY') and not session.get('WAYLAND_DISPLAY') and '/tmp' not in tops:tops.append('/tmp')
        for t in tops:base+=['--tmpfs',t]
        base+=['--ro-bind',str(root),str(root)]
        for p in (disc,*readonly):
            if p is None:continue
            p=Path(p)
            if p.resolve()!=p or not p.exists() or p==Path('/') or p==home or p in home.parents:raise ValueError('mount inválido')
            if p==disc or root not in p.parents:
                # External approved disc or engine resource only, not its parent tree.
                base+=['--ro-bind',str(p),str(p)]
        # Do not bind /run/user/<uid> as a whole: may expose Podman or D-Bus.
        # Explicit GUI/audio sockets only. X11 requires an explicitly reviewed
        # session; no blanket /tmp or runtime-dir bind.
        runtime=session.get('XDG_RUNTIME_DIR'); wayland=session.get('WAYLAND_DISPLAY')
        if runtime:
            runtime=Path(runtime)
            base+=['--dir',str(runtime)]
            if wayland:
                if not re.fullmatch(r'wayland-\d+',wayland):raise ValueError('Wayland inválido')
                sock=runtime/wayland
                if sock.resolve()!=sock or not stat.S_ISSOCK(sock.lstat().st_mode):raise ValueError('socket Wayland ausente')
                base+=['--ro-bind',str(sock),str(sock)]
            pulse=session.get('PULSE_SERVER') or 'unix:'+str(runtime/'pulse/native')
            if pulse!='unix:'+str(runtime/'pulse/native'):raise ValueError('Pulse remoto não permitido')
            sock=runtime/'pulse/native'
            if sock.exists():
                if sock.resolve()!=sock or not stat.S_ISSOCK(sock.lstat().st_mode):raise ValueError('socket Pulse inválido')
                base+=['--ro-bind',str(sock),str(sock)]
        xauth=session.get('XAUTHORITY')
        if xauth:
            p=Path(xauth)
            if not p.is_file() or p.resolve()!=p or home not in p.parents:raise ValueError('XAUTHORITY inválido')
            if root not in p.parents:base+=['--ro-bind',str(p),str(p)]
        display=session.get('DISPLAY')
        if display and not wayland:
            if not re.fullmatch(r':\d+(?:\.\d+)?',display):raise ValueError('DISPLAY não local')
            sock=Path('/tmp/.X11-unix/X'+display[1:].split('.')[0])
            if sock.resolve()!=sock or not stat.S_ISSOCK(sock.lstat().st_mode):raise ValueError('socket X11 ausente')
            base+=['--ro-bind',str(sock),str(sock)]
    base+=['--dev','/dev','--proc','/proc','--bind',str(w),str(w),'--chdir',str(root)]
    if devices:
        for dev in ('/dev/dri','/dev/snd','/dev/input'):
            if Path(dev).is_dir():base+=['--dev-bind',dev,dev]
    if rootfs is not None:
        for t in tops:base+=['--remount-ro',t]
    return base

# The same probe runs before exec in the same namespace, not only as a preflight.
# Verify all mounts: nested writable mounts from recursive binds are forbidden,
# except workspace and the pseudo-filesystems/devices explicitly needed.
PROBE_V2=r'''
import os,sys,json,hashlib
w=sys.argv[1]; paths=json.load(open(w+'/readonly.json')); outside=sys.argv[4]
if os.readlink('/proc/self/ns/net')==outside:raise RuntimeError('rede não isolada')
if not all(os.statvfs(p).f_flag & os.ST_RDONLY for p in paths):raise RuntimeError('originais graváveis')
if os.statvfs(w).f_flag & os.ST_RDONLY:raise RuntimeError('workspace não gravável')
for line in open('/proc/self/mountinfo'):
    fields=line.split(' - ',1)[0].split(); mount=fields[4].replace('\\040',' ').replace('\\011','\t').replace('\\134','\\')
    if 'rw' in fields[5].split(',') and not any(mount==p or mount.startswith(p+'/') for p in (w,'/dev','/proc')):
        raise RuntimeError('mount gravável inesperado: '+mount)
h=hashlib.sha256()
with open(sys.argv[2],'rb') as f:
    for b in iter(lambda:f.read(1048576),b''):h.update(b)
if h.hexdigest()!=sys.argv[3]:raise RuntimeError('build divergente no namespace')
# actual write probe is confined to the workspace, no writes attempted to originals
with open(w+'/.dc-namespace-probe','x') as f:f.write('ok')
os.unlink(w+'/.dc-namespace-probe')
'''


def dispositivos_pendentes(result,session):
    """Only gates explicitly requested graphical/audio session resources."""
    needs=[]
    if session.get('WAYLAND_DISPLAY'):needs+=['gpu','wayland']
    elif session.get('DISPLAY'):needs+=['gpu','x11']
    if session.get('PULSE_SERVER') or session.get('SDL_AUDIODRIVER') in ('pulse','pulseaudio') or session.get('XDG_RUNTIME_DIR') and not session.get('SDL_AUDIODRIVER'):needs.append('pulse')
    return [k for k in needs if result.get(k,{}).get('ok') is not True]


# Probe runs INSIDE exactly the bwrap used by the game. No framebuffer, no input
# events, no sound playback or game execution; ioctl only reads DRM identity.
PROBE_DISPOSITIVOS = r'''
import ctypes, socket, stat

def probe_dispositivos(sessao):
    def connect_local(path):
        try:
            if not stat.S_ISSOCK(os.lstat(path).st_mode):raise ValueError('não é socket')
            with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as s:
                s.settimeout(2);s.connect(path)
            return {'ok':True,'nivel':'conexão Unix; não testa autenticação/protocolo'}
        except (OSError,ValueError) as e:return {'ok':False,'erro':str(e)[:256]}
    result={'gpu':{'ok':False},'pulse':{'ok':False,'motivo':'sessão não informada'},'wayland':{'ok':False,'motivo':'sessão não informada'},'x11':{'ok':False,'motivo':'sessão não informada'},'snd':{},'input':{}}
    fd=None
    try:
        path='/dev/dri/renderD128'
        fd=os.open(path,os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW|os.O_NONBLOCK)
        if not stat.S_ISCHR(os.fstat(fd).st_mode):raise ValueError('render node não é dispositivo')
        class Version(ctypes.Structure):
            _fields_=[('major',ctypes.c_int),('minor',ctypes.c_int),('patchlevel',ctypes.c_int),('name_len',ctypes.c_size_t),('name',ctypes.c_void_p),('date_len',ctypes.c_size_t),('date',ctypes.c_void_p),('desc_len',ctypes.c_size_t),('desc',ctypes.c_void_p)]
        buf=ctypes.create_string_buffer(256);v=Version();v.name_len=len(buf);v.name=ctypes.addressof(buf)
        # Linux generic ioctl encoding (x86-64 Steam Deck); struct size native.
        request=(3<<30)|(ctypes.sizeof(Version)<<16)|(ord('d')<<8)
        libc=ctypes.CDLL(None,use_errno=True);libc.ioctl.argtypes=[ctypes.c_int,ctypes.c_ulong,ctypes.c_void_p];libc.ioctl.restype=ctypes.c_int
        if libc.ioctl(fd,request,ctypes.byref(v))<0:
            n=ctypes.get_errno();raise OSError(n,os.strerror(n))
        if not 0<v.name_len<=len(buf):raise ValueError('nome DRM fora do limite')
        driver=bytes(buf)[:v.name_len].rstrip(b'\x00').decode('ascii','strict')
        if not driver:raise ValueError('driver DRM vazio')
        result['gpu']={'ok':True,'driver':driver,'versao':[v.major,v.minor,v.patchlevel],'nivel':'DRM_IOCTL_VERSION; não testa Vulkan nem renderização'}
    except (OSError,ValueError) as e:result['gpu']={'ok':False,'erro':str(e)[:256]}
    finally:
        if fd is not None:os.close(fd)
    r=sessao.get('XDG_RUNTIME_DIR');wd=sessao.get('WAYLAND_DISPLAY');display=sessao.get('DISPLAY')
    if r:
        result['pulse']=connect_local(r+'/pulse/native')
        if wd:result['wayland']=connect_local(r+'/'+wd)
    if display and not wd:result['x11']=connect_local('/tmp/.X11-unix/X'+display[1:].split('.')[0])
    for key in ('snd','input'):
        try:
            nodes=sorted(os.listdir('/dev/'+key))[:128]
            paths=['/dev/'+key+'/'+n for n in nodes]
            chars=[p for p in paths if stat.S_ISCHR(os.lstat(p).st_mode)]
            result[key]={'visiveis':len(chars),'legiveis':sum(os.access(p,os.R_OK) for p in chars),'nivel':'visibilidade/permissão; nenhum evento lido'}
        except OSError as e:result[key]={'visiveis':0,'legiveis':0,'erro':str(e)[:256]}
    return result
'''
