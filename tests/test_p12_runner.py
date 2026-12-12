import inspect,hashlib,json,types,os,sys,tarfile,io
from pathlib import Path
import pytest
from dc import motor_ps2_identidade as identity,motor_ps2_config as config,motor_ps2_cena as scene
from tools import runner_deck_ps2 as m,deck_isolamento as iso,deck_preparacao as prep,deck_preflight_leve as budget
from test_m11_motor_ps2_identidade import iso as fixture_iso

def test_symlinks(tmp_path):
    g=tmp_path/'game';g.mkdir();allowed=tmp_path/'sd';allowed.mkdir();target=allowed/'disc.iso';fixture_iso(target);p=g/'disc.iso'
    try:p.symlink_to(target)
    except OSError:pytest.skip('symlink não disponível')
    assert identity.resolver_disco(p,[allowed])==target
    with pytest.raises(ValueError):identity.resolver_disco(p,[g])
    p.unlink();chain=allowed/'chain.iso';chain.symlink_to(target);p.symlink_to(chain)
    with pytest.raises(ValueError):identity.resolver_disco(p,[allowed])

def test_budget(tmp_path):
    db=tmp_path/'ledger';assert budget.reserve(db,'hotspot')==2_000_000;assert budget.reserve_bytes(db,'hotspot',148_000_000)==150_000_000
    with pytest.raises(ValueError):budget.reserve(db,'hotspot')
    assert budget.reserve(db,'other')==2_000_000

def test_namespace_command(tmp_path):
    home=tmp_path/'home';home.mkdir();root=home/'project';root.mkdir();w=root/'run';w.mkdir();fs=tmp_path/'rootfs';(fs/'usr/bin').mkdir(parents=True);(fs/'usr/lib').mkdir();(fs/'usr/bin/python3').touch();disc=tmp_path/'disk';disc.touch()
    argv=iso.sandbox_argv('/usr/bin/bwrap',root,w,rootfs=fs,home=home,disc=disc,devices=False)
    assert argv[argv.index('--ro-bind')+1:argv.index('--ro-bind')+3]==[str(fs),'/']
    assert argv[argv.index('--bind')+1:argv.index('--bind')+3]==[str(w),str(w)]
    assert '--unshare-net' in argv and '--unshare-ipc' in argv and str(disc) in argv and str(home) not in argv
    compile(iso.PROBE_V2,'probe','exec')
    with pytest.raises(ValueError):iso.raiz_container(tmp_path)

def test_tar_media_guard(tmp_path):
    p=tmp_path/'x.tar';d=tmp_path/'out';d.mkdir()
    with tarfile.open(p,'w') as t:
        for n in ('motor.log','audio.wav'):
            i=tarfile.TarInfo(n);i.size=1;t.addfile(i,io.BytesIO(b'x'))
    with pytest.raises(ValueError):m._extract(p,d,include_media=False)
    assert not list(d.iterdir())

@pytest.mark.skipif(sys.platform=='win32',reason='código remoto roda em Linux no Deck (validado no WSL)')
def test_preflight_search(tmp_path):
    root=tmp_path/'root';g=root/'games'/'gow1';d=g/'play'/'states';d.mkdir(parents=True);(d/'a.inputs').write_bytes(b'x');(d/'b.state').write_bytes(b'x');fixture_iso(g/'disc.iso')
    n={};exec(inspect.getsource(identity)+'\n'+budget.REMOTE,n);r=n['probe'](str(root),{});assert {'play/states/a.inputs','play/states/b.state'}<={x['rel'] for x in r['jogos']['gow1']['cenas_candidatas']};assert r['jogos_executados']==0

def test_auth_and_pad(tmp_path):
    raw=b'# pad\n0 plug 0\n10 button 0 a 4\n';assert prep.pad_bytes(raw,30)==raw
    with pytest.raises(ValueError):prep.pad_bytes(b'5 shell x\n',30)
    with pytest.raises(ValueError):prep.pad_bytes(raw,12)
    s=dict(cena='navio',boot_frames=30,save_frame=25,record_frames=30,rtc=1700000000,pad_boot='/a.pad',pad_boot_sha256='b'*64,pad_record='/b.pad',pad_record_sha256='c'*64);prep.validar_preparo(s)
    req=dict(plano={'jogo':'gow1'},run_id='r1');build={'sha256':'a'*64};p=tmp_path/'auth';d=dict(modo='preparacao',jogo='gow1',run_id='r1',build_sha256='a'*64,preparo_sha256=hashlib.sha256(json.dumps(s,sort_keys=True,separators=(',',':')).encode()).hexdigest(),autorizar=True,expira_epoch=20);p.write_text(json.dumps(d));assert prep.autorizar_preparo(p,req,build,s,agora=10)
    with pytest.raises(ValueError):prep.autorizar_preparo(p,req,build,s,agora=20)
    with pytest.raises(ValueError):prep.autorizar_preparo(p,req,build,dict(s,save_frame=24),agora=10)

def namespace():
    n={};src=inspect.getsource(identity)+'\n'+inspect.getsource(iso)+'\n'+inspect.getsource(prep)+'\n'+m._REMOTE;compile(src,'remote','exec');exec(src.rsplit('\ntry:\n',1)[0],n);return n

@pytest.mark.skipif(sys.platform=='win32',reason='código remoto roda em Linux no Deck (validado no WSL)')
def test_remote_preparation(tmp_path,monkeypatch):
    root=tmp_path/'root';g=root/'games'/'gow1';g.mkdir(parents=True);fixture_iso(g/'disc.iso');(g/'gow1.ps2').write_bytes(b'original');b=root/'build'/'native-gow1'/'ps2run';b.parent.mkdir(parents=True);b.write_bytes(b'fake motor not executed');n=namespace();i=n['main'](dict(action='identify',root=str(root),jogo='gow1'));b.with_name('ps2run.provenance.json').write_text(json.dumps(dict(sha256=i['build_sha256'],elf_sha256=i['elf_sha256'],revisao='a'*40)))
    lib=root/'lib.so';lib.write_bytes(b'fake');res=root/'shaders';res.mkdir();(res/'x').write_bytes(b'fake');script=root/'boot.pad';script.write_text('0 plug 0\n');record=root/'record.pad';record.write_text('0 plug 0\n5 button 0 a 4\n');calls=[]
    monkeypatch.setattr(n['shutil'],'which',lambda name:'/fake/bwrap');monkeypatch.setattr(n['shutil'],'disk_usage',lambda path:types.SimpleNamespace(free=100*1024**3))
    monkeypatch.setattr(n['subprocess'],'run',lambda argv,**kw:types.SimpleNamespace(returncode=0))
    class Process:
        pid=123
        def __init__(self,argv,**kw):
            calls.append(argv);self.done=False;assert '--unshare-net' in argv and '--ro-bind' in argv and '--bind' in argv
            gd=Path(argv[argv.index('--game-dir')+1]);card=gd/'gow1.ps2'
            if '--save-state' in argv:Path(argv[argv.index('--save-state')+1].split(':',1)[1]).write_bytes(b'fake state');card.write_bytes(b'boot copy')
            elif '--record' in argv:assert card.read_bytes()==b'boot copy';Path(argv[argv.index('--record')+1]).write_bytes(b'fake replay');card.write_bytes(b'record changed')
            elif '--replay' in argv:assert card.read_bytes()==b'boot copy';assert 'PS2_PAD_SCRIPT' not in kw['env'];assert Path(argv[argv.index('--replay')+1]).read_bytes()==b'fake replay'
            else:raise AssertionError('unexpected run')
        def wait(self,timeout=None):self.done=True;return 0
        def poll(self):return 0 if self.done else None
    monkeypatch.setattr(n['subprocess'],'Popen',Process)
    c=scene.validar(dict(cena='navio',state='cenas/navio.state',replay='cenas/navio.inputs',frames=30,rtc=1700000000,aquecimento=0));p=dict(cena='navio',boot_frames=30,save_frame=20,record_frames=30,rtc=c['rtc'],pad_boot=str(script),pad_boot_sha256=identity.sha256(script),pad_record=str(record),pad_record_sha256=identity.sha256(record));d=dict(action='prepare',root=str(root),jogo='gow1',run_id='r1',serial=i['serial'],elf_sha256=i['elf_sha256'],build_sha256=i['build_sha256'],revisao='a'*40,timeout_s=120,env={'PS2_GS':'pcsx2'},options=['--fullscreen'],scene=c,scene_args=scene.argv(c),recursos={'PS2_PCSX2GS_LIB':str(lib),'PS2_PCSX2GS_RES':str(res)},sessao={},condicoes={},preparo=p)
    r=n['main'](d);assert r['validacao_motor']==0 and not r['certificado'] and len(calls)==3 and (g/'gow1.ps2').read_bytes()==b'original' and not (g/'cenas').exists();w=Path(r['workspace']);assert not (w/'evidencias.tar').exists()
    with pytest.raises(ValueError):prep.promover(w,g,'navio',autorizado=True)
    out=prep.promover(w,g,'navio',autorizado=True,validar_script=lambda *a:0);assert set(out)=={'navio.state','navio.inputs'}
    with pytest.raises(FileExistsError):prep.promover(w,g,'navio',autorizado=True,aceitar_motor_direto=True)

def test_runner_budget_and_transport(tmp_path,monkeypatch):
    key=tmp_path/'key';key.touch();monkeypatch.setenv('DC_DECK_KEY',str(key));monkeypatch.setenv('DC_DECK_HOST','deck-test.invalid');root='/home/deck/native/ps2-auto';rid='run1';dest=tmp_path/rid;dest.mkdir();c=dict(cena='navio',state='cenas/navio.state',replay='cenas/navio.inputs',frames=30,rtc=1700000000,aquecimento=0);p=dict(jogo='gow1',serial='SCUS-97399',elf_sha256='a'*64,elf_sha1=None,overlays=None,patches=None,escala=2,texturas=None);build=dict(sha256='b'*64,revisao='c'*40);plan=config.planejar(p,root,pasta_execucao=root+'/work/dc-runs/'+rid);req=dict(plano=plan,run_id=rid,timeout_s=100);db=tmp_path/'ledger';out=io.BytesIO()
    with tarfile.open(fileobj=out,mode='w') as t:
        for name in ('motor.log','quedas.log','identidade.json'):
            e=tarfile.TarInfo(name);e.size=2;t.addfile(e,io.BytesIO(b'{}'))
    payload=out.getvalue();calls=[]
    def fake(argv,data,timeout,cap=budget.CAP):
        calls.append(argv)
        if len(calls)==1:
            assert 'distrobox' not in argv[-1];assert len(data)<budget.INPUT_CAP;compile(data,'remote','exec');r=dict(archive=root+'/work/dc-runs/'+rid+'/evidencias.tar',bytes=len(payload),archive_sha256=hashlib.sha256(payload).hexdigest(),returncode=0,timeout=False,isolamento_confirmado=True,identidade_confirmada=True)
            return (m.MARK+json.dumps(r)).encode(),b''
        assert cap==len(payload);return payload,b''
    monkeypatch.setattr(budget,'bounded_transport',fake)
    runner=m.RunnerDeckPS2(raiz=root,cena=c,build=build,rootfs='/home/deck/rootfs',build_path=root+'/work/dc-runs/isolated/src/ps2run',recursos={'PS2_PCSX2GS_LIB':root+'/lib.so','PS2_PCSX2GS_RES':root+'/res'},ledger=db,session_budget='hotspot',evidence_limit=100000)
    r=runner(req,timeout_s=100,destino=dest);assert r['returncode']==0 and not r['fotos'] and len(calls)==2
    assert budget.reserve_bytes(db,'hotspot',147900000)==150000000
    with pytest.raises(ValueError):runner.identificar('gow1')
    assert len(calls)==2

def test_bounded_transport():
    out,_=budget.bounded_transport([sys.executable,'-c','import sys; sys.stdout.buffer.write(sys.stdin.buffer.read())'],b'x'*10,timeout=10,cap=10);assert out==b'x'*10
    with pytest.raises(RuntimeError):budget.bounded_transport([sys.executable,'-c','print("x"*10000)'],b'',timeout=10,cap=10)


def test_podman_unshare_monta_rootfs_aprovado(monkeypatch):
    from tools import runner_deck_ps2 as rd
    from test_m11_motor_ps2_sessao import exemplo, build
    with pytest.raises(ValueError):
        rd.RunnerDeckPS2(raiz='/home/deck/native/ps2-auto', cena=exemplo(), build=build(), podman_unshare=True)
    vistos = []
    def fake(argv, **k):
        vistos.append(argv)
        class P: returncode = 0; stdout = 'DC_PS2_RESULT={"ok":true}\n'; stderr = ''
        return P()
    import os
    monkeypatch.setenv('DC_DECK_HOST', 'steamdeck')
    r = rd.RunnerDeckPS2(raiz='/home/deck/native/ps2-auto', cena=exemplo(), build=build(), transport=fake,
                         rootfs='/home/deck/.local/share/containers/storage/overlay/abc/merged', podman_unshare=True)
    key = os.environ.get('DC_DECK_KEY')
    if not key or not os.path.isfile(os.path.expanduser(key)):
        pytest.skip('sem DC_DECK_KEY local para montar argv')
    r._ssh({'action': 'identify'}, 5)
    cmd = vistos[0][-1]
    assert cmd.startswith('podman unshare sh -c') and '/usr/bin/python3 -I -' in cmd and '/home/deck/.local/share/containers/storage/overlay/abc/merged' in cmd and 'distrobox' not in cmd
