import hashlib,pytest
from dc import motor_ps2_handler as m,registro_handlers_v2
def perfil(j,serial):
    return dict(jogo=j,serial=serial,elf_sha256='a'*64,elf_sha1=None,overlays=None,patches=None,escala=None,texturas=None)
LINE='2026-12-07 12:00:00 ; dur=1000 ; lentos=5 ; pior=40 ; perdido=100 ; gpu=98 ; vu1=12 ; emu=20 ; setores=4 ; setor=100 ; vu_novos=2 ; tex_hd=3 ; pipelines=1 ; video=none'
LOG='[gow-pad2] read buttons=ffff sticks=128,128,128,128\n[gow-pad2] read buttons=bfff sticks=10,128,255,128\n'

def cfg(tmp_path):return dict(raiz='/home/deck/native/ps2-auto',raiz_evidencias=str(tmp_path),run_id='test-1',timeout_s=60)
def runner(req,*,timeout_s,destino):
    assert timeout_s==60 and req['plano']['memcard'].endswith('/test-1/gow1.ps2')
    (destino/'stdout.log').write_text(LOG);(destino/'quedas.log').write_text(LINE);(destino/'foto.png').write_bytes(b'\x89PNG\r\n\x1a\n'+b'fixture')
    return dict(returncode=0,timeout=False,isolamento_confirmado=True,identidade_confirmada=True,log='stdout.log',quedas='quedas.log',fotos=['foto.png'])

def test_dry_run(tmp_path):
    a=m.executar(perfil('gow1','SCUS-97399'),cfg(tmp_path),runner=lambda *a,**k:pytest.fail('runner chamado'),autorizar=lambda *a:pytest.fail('autorização chamada'))
    assert a['estado']=='planejado' and not list(tmp_path.iterdir()) and not a['certificado']

def test_autorizacao(tmp_path):
    with pytest.raises(ValueError):m.executar(perfil('gow1','SCUS-97399'),cfg(tmp_path),runner=runner,autorizar=lambda x:False,dry_run=False)
    assert not list(tmp_path.iterdir())

def test_evidencia_e_registro(tmp_path):
    a=m.executar(perfil('gow1','SCUS-97399'),cfg(tmp_path),runner=runner,autorizar=lambda x:True,dry_run=False)
    p=tmp_path/'test-1'/'evidencia.json';assert a['sha256']==hashlib.sha256(p.read_bytes()).hexdigest() and a['estado']=='execucao_observada' and not a['certificado']
    assert len(a['arquivos'])==3 and a['cobertura']['controle']['leitura']==2
    r=m.registrar({},lambda:a,lambda k,s:k=='motor_ps2' and s==a['sha256']);assert r['handlers']['motor_ps2']()==a['sha256'] and 'motor_ps2' not in registro_handlers_v2.NIVEIS['Native']
    with pytest.raises(ValueError):m.executar(perfil('gow1','SCUS-97399'),cfg(tmp_path),runner=runner,autorizar=lambda x:True,dry_run=False)

def test_timeout(tmp_path):
    def fail(*a,**k):return dict(returncode=-1,timeout=True,isolamento_confirmado=True,identidade_confirmada=True)
    with pytest.raises(ValueError):m.executar(perfil('gow1','SCUS-97399'),cfg(tmp_path),runner=fail,autorizar=lambda x:True,dry_run=False)
    assert not (tmp_path/'test-1'/'evidencia.json').exists()

def test_escape(tmp_path):
    def bad(req,*,timeout_s,destino):
        r=runner(req,timeout_s=timeout_s,destino=destino);r['log']='../externo';return r
    with pytest.raises(ValueError):m.executar(perfil('gow1','SCUS-97399'),cfg(tmp_path),runner=bad,autorizar=lambda x:True,dry_run=False)
    assert not (tmp_path/'test-1'/'evidencia.json').exists()


def test_fabrica_injetada(tmp_path):
    p=perfil('gow1','SCUS-97399');c=cfg(tmp_path);called=[]
    def cli(argv,handlers,verify):
        if '--dry-run' in argv:
            assert not handlers
        else:
            assert 'motor_ps2' in handlers;called.append(handlers['motor_ps2']())
        return 0
    assert m.executar_fabrica(['gow1','--dry-run'],perfil=p,config=c,handlers={},verificar=lambda *a:True,cli=cli)==0
    assert not list(tmp_path.iterdir())
    assert m.executar_fabrica(['gow1'],perfil=p,config=c,handlers={},verificar=lambda *a:True,runner=runner,autorizar=lambda x:True,cli=cli)==0
    assert len(called)==1


def test_revalidacao(tmp_path):
    a=m.executar(perfil('gow1','SCUS-97399'),cfg(tmp_path),runner=runner,autorizar=lambda x:True,dry_run=False)
    assert m.verificar_evidencia(tmp_path,'test-1',a['sha256'])
    (tmp_path/'test-1'/'stdout.log').write_text('alterado')
    assert not m.verificar_evidencia(tmp_path,'test-1',a['sha256'])
