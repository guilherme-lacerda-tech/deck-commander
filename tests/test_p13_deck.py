import ctypes,inspect,json,os,socket,stat,types,sys,hashlib
from pathlib import Path
import pytest
from tools import deck_isolamento as iso,runner_deck_ps2 as runner,deck_preparacao as prep
from dc import motor_ps2_identidade as identity

@pytest.mark.parametrize('uid,mapping,want',[(0,'0 1000 1\n1 100000 65536\n',1000),(1000,'0 0 4294967295\n',1000),(8,'0 1000 16\n',1008)])
def test_uid(uid,mapping,want):assert iso.uid_externo(uid,mapping)==want
@pytest.mark.parametrize('uid,mapping',[(0,'0 0 1'),(1,'0 1000 1'),(0,'bad'),(0,'0 1000 1\n0 1001 1'),(0,'0 1000 0')])
def test_uid_refusal(uid,mapping):
    with pytest.raises(ValueError):iso.uid_externo(uid,mapping)

@pytest.mark.skipif(sys.platform!='linux',reason='namespace Linux')
def test_session_mapping(monkeypatch):
    monkeypatch.setattr(iso,'uid_externo',lambda:1000)
    monkeypatch.setattr(iso.os,'getuid',lambda:0,raising=False)
    real_lstat=Path.lstat;real_resolve=Path.resolve
    def ls(p):
        if str(p)=='/run/user/1000':return types.SimpleNamespace(st_mode=stat.S_IFDIR|0o700,st_uid=0)
        return real_lstat(p)
    def res(p,*a,**kw):return p if str(p)=='/run/user/1000' else real_resolve(p,*a,**kw)
    monkeypatch.setattr(Path,'lstat',ls);monkeypatch.setattr(Path,'resolve',res)
    s={'XDG_RUNTIME_DIR':'/run/user/1000','WAYLAND_DISPLAY':'wayland-0','PULSE_SERVER':'unix:/run/user/1000/pulse/native'}
    assert iso.validar_sessao(s)==s
    for bad in (dict(s,XDG_RUNTIME_DIR='/run/user/0'),dict(s,PULSE_SERVER='tcp:evil:1234'),dict(s,WAYLAND_DISPLAY='../x'),dict(s,DISPLAY='host:0'),{'WAYLAND_DISPLAY':'wayland-0'}):
        with pytest.raises(ValueError):iso.validar_sessao(bad)

def test_device_probe_fake(tmp_path):
    if not hasattr(socket,'AF_UNIX'):pytest.skip('AF_UNIX indisponível')
    pulse=tmp_path/'pulse';pulse.mkdir();sp=pulse/'native';sw=tmp_path/'wayland-0'
    # Use actual Unix connections where supported, fake the DRM character node.
    try:
        s1=socket.socket(socket.AF_UNIX);s2=socket.socket(socket.AF_UNIX);s1.bind(str(sp));s2.bind(str(sw));s1.listen();s2.listen()
    except OSError:pytest.skip('socket Unix indisponível')
    closed=[];opened=[];called=[]
    def op(path,flags):opened.append((path,flags));return 77
    fake_os=types.SimpleNamespace(**{k:getattr(os,k) for k in ('O_RDONLY','O_CLOEXEC','O_NOFOLLOW','O_NONBLOCK','R_OK','strerror','listdir','lstat','access') if hasattr(os,k)})
    if not hasattr(fake_os,'O_NOFOLLOW') or not hasattr(fake_os,'O_CLOEXEC'):
        s1.close();s2.close();pytest.skip('flags Linux indisponíveis')
    fake_os.open=op;fake_os.fstat=lambda fd:types.SimpleNamespace(st_mode=stat.S_IFCHR);fake_os.close=closed.append
    class Ioctl:
        def __call__(self,fd,request,ptr):
            called.append(request);v=ptr._obj;ctypes.memmove(v.name,b'amdgpu',6);v.name_len=6;v.major=3;v.minor=5;return 0
    fake=types.SimpleNamespace(**{k:getattr(ctypes,k) for k in ('Structure','c_int','c_size_t','c_void_p','c_ulong','create_string_buffer','addressof','sizeof','byref','get_errno')});fake.CDLL=lambda *a,**kw:types.SimpleNamespace(ioctl=Ioctl())
    ns={'os':fake_os};exec(iso.PROBE_DISPOSITIVOS,ns);ns['ctypes']=fake
    try:
        result=ns['probe_dispositivos']({'XDG_RUNTIME_DIR':str(tmp_path),'WAYLAND_DISPLAY':'wayland-0'})
        assert result['gpu']['driver']=='amdgpu' and result['gpu']['versao']==[3,5,0] and result['pulse']['ok'] and result['wayland']['ok']
        assert called[0]&0xffff==0x6400 and opened[0][0]=='/dev/dri/renderD128' and opened[0][1]&os.O_ACCMODE==os.O_RDONLY and closed==[77]
        for s in (s1,s2):c,_=s.accept();c.settimeout(1);assert c.recv(1)==b'';c.close()
    finally:s1.close();s2.close()

def test_probe_missing_device(monkeypatch):
    ns={'os':types.SimpleNamespace(open=lambda *a:(_ for _ in ()).throw(PermissionError('denied')),O_RDONLY=0,O_CLOEXEC=0,O_NOFOLLOW=0,O_NONBLOCK=0,listdir=lambda *a:(_ for _ in ()).throw(FileNotFoundError('missing')))};exec(iso.PROBE_DISPOSITIVOS,ns)
    r=ns['probe_dispositivos']({});assert not r['gpu']['ok'] and not r['pulse']['ok'] and r['input']['visiveis']==0

@pytest.mark.skipif(sys.platform!='linux',reason='namespace Linux')
def test_remote_preflight_contract(tmp_path,monkeypatch):
    ns={};src=inspect.getsource(identity)+'\n'+inspect.getsource(iso)+'\n'+inspect.getsource(prep)+'\n'+runner._REMOTE;compile(src,'remote','exec');exec(src.rsplit('\ntry:\n',1)[0],ns)
    root=tmp_path/'root';g=root/'games'/'gow1';g.mkdir(parents=True);disc=g/'disc.iso';disc.touch();binary=root/'ps2run';binary.touch();provenance=root/'ps2run.provenance.json';provenance.touch()
    monkeypatch.setattr(ns['shutil'],'which',lambda *a:'/fake/bwrap')
    def fake(argv,**kw):
        code=argv[argv.index('-c')+1];compile(code,'probe','exec');assert 'DRM_IOCTL_VERSION' in code and '--unshare-net' in argv and str(binary) in argv;assert json.loads(argv[-1])=={}
        return types.SimpleNamespace(stdout=json.dumps({'gpu':{'ok':True,'driver':'amdgpu'},'pulse':{'ok':False}}).encode())
    monkeypatch.setattr(ns['subprocess'],'run',fake)
    r=ns['preflight_namespace']({'sessao':{}},root,g,disc,binary,provenance,{'build_confirmado':True,'build_sha256':'a'*64});assert r['gpu_testada'] and not r['jogo_executado'] and r['isolamento_confirmado']

@pytest.mark.parametrize('game',['gow1','gow2','dmc3','sotc'])
def test_build_path_per_game(game,monkeypatch):
    root='/home/deck/native/ps2-auto';build=root+'/work/dc-runs/build-'+game+'/ps2run';scene=dict(cena='navio',state='cenas/navio.state',replay='cenas/navio.inputs',frames=30,rtc=1700000000,aquecimento=0)
    r=runner.RunnerDeckPS2(raiz=root,cena=scene,build={'sha256':'a'*64,'revisao':'b'*40},build_path=build)
    monkeypatch.setattr(r,'_ssh',lambda data,timeout:data);assert r.identificar(game)['build_path']==build
    assert r.preflight_isolamento(game)['jogo']==game

def test_no_unverified_axis():
    assert prep.pad_bytes(b'0 plug 0\n4 button 0 x 2\n',30)
    with pytest.raises(ValueError):prep.pad_bytes(b'0 axis 0 lx 255 20\n',30)


def test_dispositivos_gate():
    s={'WAYLAND_DISPLAY':'wayland-0','XDG_RUNTIME_DIR':'/run/user/1000'}
    assert iso.dispositivos_pendentes({'gpu':{'ok':True},'wayland':{'ok':False},'pulse':{'ok':True}},s)==['wayland']
    assert iso.dispositivos_pendentes({'gpu':{'ok':False}}, {})==[]
    assert iso.dispositivos_pendentes({'gpu':{'ok':True},'x11':{'ok':True}}, {'DISPLAY':':0','SDL_AUDIODRIVER':'dummy'})==[]

@pytest.mark.parametrize('jogo',['gow1','gow2','dmc3','sotc'])
def test_promover_por_jogo(tmp_path,jogo):
    root=tmp_path/'root';w=root/'work'/'dc-runs'/'run1';g=root/'games'/jogo;g.mkdir(parents=True);p=w/'preparo';p.mkdir(parents=True)
    artifacts={}
    for n in ('navio.state','navio.inputs'):
        f=p/n;f.write_bytes(n.encode());artifacts[n]=prep.arquivo_preparo(f)
    report={'jogo':jogo,'cena':'navio','validacao_motor':0,'isolamento_confirmado':True,'artefatos':artifacts};(w/'preparacao.json').write_text(json.dumps(report))
    with pytest.raises(ValueError):prep.promover(w,g,'navio',jogo=jogo,autorizado=False)
    with pytest.raises(ValueError):prep.promover(w,g,'navio',jogo='gow2' if jogo!='gow2' else 'gow1',autorizado=True,aceitar_motor_direto=True)
    r=prep.promover(w,g,'navio',jogo=jogo,autorizado=True,validar_script=lambda *a:0)
    assert r==artifacts and (g/'cenas'/'navio.inputs').read_bytes()==b'navio.inputs'


def test_pad_gramatica_real_window_cpp():
    # host/window.cpp (06587a27): axis <n> <eixo SDL> <valor> <quadros>; nomes SDL; pads 0..3
    assert prep.pad_bytes(b'0 plug 0\n10 axis 0 lefty -32768 30\n10 axis 0 righttrigger 32767 5\n50 button 0 dpup 2\n60 unplug 0\n',100)
    for ruim in (b'0 axis 0 leftx 40000 5\n',b'0 axis 0 lefttrigger -1 5\n',b'0 axis 0 +leftx 100 5\n',b'0 axis 0 leftx 10\n',
                 b'0 button 0 up 2\n',b'0 button 0 l1 2\n',b'0 plug 4\n',b'90 axis 0 leftx 1 20\n'):
        with pytest.raises(ValueError):prep.pad_bytes(ruim,100)
