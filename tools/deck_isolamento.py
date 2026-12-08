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


def sandbox_argv(bwrap,root,w,*,rootfs=None,disc=None,home=None,session=None,devices=True,readonly=()):
    """Mount approved sources at their original paths; caller supplies exact file list."""
    root=Path(root); w=Path(w); session=session or {}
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
            if str(runtime)!=f'/run/user/{os.getuid()}':raise ValueError('XDG_RUNTIME_DIR inválido')
            base+=['--dir',str(runtime)]
            if wayland:
                if not re.fullmatch(r'wayland-\d+',wayland):raise ValueError('Wayland inválido')
                sock=runtime/wayland
                if not stat.S_ISSOCK(sock.lstat().st_mode):raise ValueError('socket Wayland ausente')
                base+=['--ro-bind',str(sock),str(sock)]
            pulse=session.get('PULSE_SERVER') or 'unix:'+str(runtime/'pulse/native')
            if pulse!='unix:'+str(runtime/'pulse/native'):raise ValueError('Pulse remoto não permitido')
            sock=runtime/'pulse/native'
            if sock.exists():
                if not stat.S_ISSOCK(sock.lstat().st_mode):raise ValueError('socket Pulse inválido')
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
            if not stat.S_ISSOCK(sock.lstat().st_mode):raise ValueError('socket X11 ausente')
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
