import hashlib,io,json,shlex,tarfile,types
from pathlib import Path
import os,sys
import pytest
from tools import runner_deck_ps2 as m
from dc import motor_ps2_handler
from test_m11_motor_ps2_identidade import iso
from test_m11_motor_ps2_sessao import perfil,build,cfg
from test_m11_motor_ps2_cena import exemplo

def tar(p,files):
    with tarfile.open(p,'w') as t:
        for n,b in files.items():
            x=tarfile.TarInfo(n);x.size=len(b);t.addfile(x,io.BytesIO(b))

def test_transport(tmp_path,monkeypatch):
    key=tmp_path/'fake-key';key.touch();monkeypatch.setenv('DC_DECK_HOST','deck-test.invalid');monkeypatch.setenv('DC_DECK_KEY',str(key));calls=[]
    dest=tmp_path/'run01';dest.mkdir();a=tmp_path/'source.tar';tar(a,{'motor.log':b'log','quedas.log':b'','identidade.json':b'{}','frametimes.csv':b'a','descobertas.json':b'{}','fotos/test.png':b'\x89PNG\r\n\x1a\n'})
    request=motor_ps2_handler.executar(perfil(),cfg(tmp_path),dry_run=True);request.pop('estado');request.pop('certificado')
    def fake(argv,**kwargs):
        calls.append(argv)
        assert 'BatchMode=yes' in argv and 'StrictHostKeyChecking=yes' in argv
        if argv[0]=='ssh':
            assert 'distrobox enter dcbuild' in argv[-1];assert 'def main(d)' in kwargs['input'];compile(kwargs['input'],'remote','exec');d=json.loads(shlex.split(argv[-1])[-1]);assert d['scene']['frames']==4201
            result=dict(archive='/home/test/native/work/dc-runs/run01/evidencias.tar',bytes=a.stat().st_size,archive_sha256=hashlib.sha256(a.read_bytes()).hexdigest(),returncode=0,timeout=False,isolamento_confirmado=True,identidade_confirmada=True)
            return types.SimpleNamespace(returncode=0,stdout=m.MARK+json.dumps(result),stderr='')
        assert argv[0]=='scp';Path(argv[-1]).write_bytes(a.read_bytes());return types.SimpleNamespace(returncode=0,stdout='',stderr='')
    runner=m.RunnerDeckPS2(raiz='/home/test/native',cena=exemplo(),build=build(),recursos={'PS2_PCSX2GS_LIB':'/home/test/lib.so','PS2_PCSX2GS_RES':'/home/test/res'},transport=fake,include_media=True)
    r=runner(request,timeout_s=600,destino=dest);assert r['fotos']==['fotos/test.png'] and r['isolamento_confirmado'];assert (dest/'motor.log').read_text()=='log';assert len(calls)==2
    request['plano']['ps2run_argv'][0]='/tmp/evil'
    with pytest.raises(ValueError):runner(request,timeout_s=600,destino=dest)
    assert len(calls)==2

@pytest.mark.parametrize('name',['../evil','/etc/passwd','fotos/../evil.png','fotos/x.exe'])
def test_tar_traversal(tmp_path,name):
    p=tmp_path/'a.tar';tar(p,{'motor.log':b'x',name:b'y'});d=tmp_path/'dest';d.mkdir()
    with pytest.raises(ValueError):m._extract(p,d)
    assert not list(d.iterdir())

def test_tar_link(tmp_path):
    p=tmp_path/'a.tar';d=tmp_path/'dest';d.mkdir()
    with tarfile.open(p,'w') as t:
        x=tarfile.TarInfo('motor.log');x.type=tarfile.SYMTYPE;x.linkname='/tmp/file';t.addfile(x)
    with pytest.raises(ValueError):m._extract(p,d)

def remote_namespace():
    import inspect
    n={};exec(inspect.getsource(m.identity)+'\n'+inspect.getsource(m.isolation)+'\n'+inspect.getsource(m.prep)+'\n'+m._REMOTE.rsplit('\ntry:\n',1)[0],n);return n

def test_remote_identity_refusal(tmp_path,monkeypatch):
    root=tmp_path/'root';g=root/'games'/'gow1';g.mkdir(parents=True);b=root/'build'/'native-gow1'/'ps2run';b.parent.mkdir(parents=True);b.write_bytes(b'fake binary NOT executed');elf=iso(g/'disc.iso');n=remote_namespace();d=dict(action='identify',root=str(root),jogo='gow1');r=n['main'](d);assert r['serial']=='SCUS-97399' and r['build_confirmado'] is False
    b.with_name('ps2run.provenance.json').write_text(json.dumps(dict(sha256=r['build_sha256'],elf_sha256=r['elf_sha256'],revisao='a'*40)));r=n['main'](d);assert r['build_confirmado']
    d.update(action='run',serial=r['serial'],elf_sha256=r['elf_sha256'],build_sha256=r['build_sha256'],revisao=r['revisao'],timeout_s=90)
    monkeypatch.setattr(n['shutil'],'which',lambda name:None)
    with pytest.raises(ValueError,match='bwrap'):n['main'](d)
    assert not (root/'work').exists()
    d['elf_sha256']='0'*64
    with pytest.raises(ValueError,match='identidade'):n['main'](d)


@pytest.mark.skipif(sys.platform=='win32',reason='o programa remoto roda em Linux; symlink exige privilégio no Windows (validado no WSL)')
def test_remote_workspace_and_discoveries(tmp_path,monkeypatch):
    root=tmp_path/'root';g=root/'games'/'gow1';g.mkdir(parents=True);b=root/'build'/'native-gow1'/'ps2run';b.parent.mkdir(parents=True);b.write_bytes(b'fake binary NOT executed');iso(g/'disc.iso');(g/'gow1.ps2').write_bytes(b'original save');(g/'states').mkdir();(g/'states'/'navio.state').write_bytes(b'original state');(g/'replays').mkdir();(g/'replays'/'navio.pad').write_text('fake replay');(g/'entries.txt').write_text('existing');(g/'tex_hd').mkdir();(g/'tex_hd'/'texture.png').write_bytes(b'fake texture')
    lib=root/'lib.so';lib.write_bytes(b'fake lib');res=root/'res';res.mkdir();(res/'shader').write_bytes(b'fake shader');n=remote_namespace();i=n['main'](dict(action='identify',root=str(root),jogo='gow1'));b.with_name('ps2run.provenance.json').write_text(json.dumps(dict(sha256=i['build_sha256'],elf_sha256=i['elf_sha256'],revisao='a'*40)))
    monkeypatch.setattr(n['shutil'],'which',lambda name:'/fake/bwrap');monkeypatch.setattr(n['shutil'],'disk_usage',lambda path:types.SimpleNamespace(free=100*1024**3));calls=[]
    def fake_probe(args,**kw):
        calls.append(args);assert '--ro-bind' in args and '--bind' in args and '--unshare-pid' in args;return types.SimpleNamespace(returncode=0)
    class Process:
        pid=12345
        def __init__(self,args,**kw):
            calls.append(args);assert kw['start_new_session'] is True;w=root/'work'/'dc-runs'/'r1';assert str(w/'game') in args and str(g/'disc.iso') in args and str(w/'game'/'gow1.ps2') in args
            assert (w/'game'/'disc.iso').is_symlink() and (w/'game'/'tex_hd').is_symlink();assert (w/'game'/'gow1.ps2').read_bytes()==b'original save'
            (w/'game'/'gow1.ps2').write_bytes(b'changed copy');(w/'game'/'entries.txt').write_text('new entries');(w/'frametimes.csv').write_text('synthetic evidence');kw['stdout'].write(b'fake engine log\n');self.done=False
        def wait(self,timeout=None):self.done=True;return 0
        def poll(self):return 0 if self.done else None
    monkeypatch.setattr(n['subprocess'],'run',fake_probe);monkeypatch.setattr(n['subprocess'],'Popen',Process)
    from dc import motor_ps2_cena
    c=motor_ps2_cena.validar(exemplo());w=root/'work'/'dc-runs'/'r1'
    d=dict(action='run',root=str(root),jogo='gow1',run_id='r1',serial=i['serial'],elf_sha256=i['elf_sha256'],build_sha256=i['build_sha256'],revisao='a'*40,timeout_s=120,env={'PS2_GS':'pcsx2','PS2_PCSX2GS_TEX':str(g/'tex_hd')},options=['--fullscreen','--widescreen'],scene=c,scene_args=motor_ps2_cena.argv(c),recursos={'PS2_PCSX2GS_LIB':str(lib),'PS2_PCSX2GS_RES':str(res)},sessao={},condicoes={})
    r=n['main'](d);assert r['returncode']==0 and r['isolamento_confirmado'] and r['identidade_confirmada'];assert not (w/'pidfile').exists();assert (g/'gow1.ps2').read_bytes()==b'original save' and (g/'entries.txt').read_text()=='existing';x=json.loads((w/'descobertas.json').read_text());assert {v['arquivo'] for v in x['arquivos']}=={'gow1.ps2','entries.txt'} and not x['mesclado'];assert len(calls)==3
    with tarfile.open(r['archive']) as t:assert 'motor.log' in t.getnames() and not any('gow1.ps2' in a for a in t.getnames())
