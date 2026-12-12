import json
from pathlib import Path
import pytest
from dc import motor_ps2_sessao as m,motor_ps2_cena
def exemplo():return dict(cena='combate',state='states/navio.state',replay='replays/navio.pad',frames=4201,rtc=1700000000,aquecimento=600,expect={'buttons':['cross'],'sticks':[0]})
def gerar(p,n,dt=16.6):
    ns=int(dt*1000000)
    p.write_text('quadro,ms,elapsed_ns,epoch_ms,setores,vu_novos,tex_hd,pipelines\n'+'\n'.join(f'{i},{dt},{(i-1)*ns},{1700000000000+(i-1)*ns//1000000},{i//10},0,0,0' for i in range(2,n+2))+'\n')

def perfil():return dict(jogo='gow1',serial='SCUS-97399',elf_sha256='a'*64,elf_sha1=None,overlays=None,patches=None,escala=2,texturas=None)
def build():return dict(sha256='b'*64,revisao='c'*40)
def cfg(p):return dict(raiz='/home/test/native',raiz_evidencias=str(p),run_id='run01',timeout_s=600)
def runner(c):
    c=motor_ps2_cena.validar(c)
    def fake(request,*,timeout_s,destino):
        d=Path(destino);(d/'motor.log').write_text('[gow-pad2] read buttons=bfff sticks=128,128,128,128\n');(d/'quedas.log').touch();gerar(d/'frametimes.csv',c['frames']-1);(d/'descobertas.json').write_text('{"mesclado":false}')
        r=dict(run_id=request['run_id'],jogo='gow1',elf_sha256='a'*64,build_sha256='b'*64,revisao='c'*40,roteiro=c,cena=c['cena'],frames=c['frames'],rtc=c['rtc'],aquecimento=c['aquecimento'],motor='ps2run',certificado=False,isolamento_confirmado=True,build_confirmado=True,returncode=0,timeout=False,deck_modelo_observado=True)
        r.update({k:'d'*64 for k in ('state_sha256','replay_sha256','memcard_sha256','snapshot_sha256','disc_sha256','config_sha256','ambiente_sha256','condicoes_sha256')});(d/'identidade.json').write_text(json.dumps(r));return dict(returncode=0,timeout=False,isolamento_confirmado=True,identidade_confirmada=True,log='motor.log',quedas='quedas.log',fotos=[],extras=['identidade.json','descobertas.json','frametimes.csv'])
    return fake

def test_integracao(tmp_path):
    c=exemplo();r=m.executar(perfil(),cfg(tmp_path),cena=c,build=build(),dry_run=True);assert r['estado']=='planejado' and not list(tmp_path.iterdir())
    with pytest.raises(ValueError):m.executar(perfil(),cfg(tmp_path),cena=c,build=build(),runner=runner(c),autorizar=lambda q:False,dry_run=False)
    assert not list(tmp_path.iterdir())
    seen=[];r=m.executar(perfil(),cfg(tmp_path),cena=c,build=build(),runner=runner(c),autorizar=lambda q:seen.append(q) or True,confirmar_deck=False,dry_run=False);assert seen[0]['cena']['cena']=='combate';assert r['gate']['estado']=='inconclusivo' and not r['certificado'];assert m.verificar(tmp_path,'run01',r['sha256']);(tmp_path/'run01'/'frametimes.csv').write_text('alterado');assert not m.verificar(tmp_path,'run01',r['sha256'])

def test_plano():
    p={'etapas':[dict(id='port_plano',depende=[],fingerprint='a'),dict(id='gate_deck',depende=['port_plano'],fingerprint='b')]};r=m.inserir_etapa(p,cena=exemplo(),build=build(),run_id='a');assert [e['id'] for e in r['etapas']]==['port_plano','motor_ps2','gate_deck'];assert r['etapas'][-1]['depende']==['motor_ps2'];assert len(p['etapas'])==2


def test_triplo(tmp_path):
    c=exemplo();r=m.executar_tres(perfil(),cfg(tmp_path),cena=c,build=build(),runner_factory=lambda *_:runner(c),autorizar=lambda _:True,dry_run=False)
    assert r['comparacao']['estado']=='inconclusivo' and not r['certificado'];assert m.verificar_tres(tmp_path,'run01',r['sha256']);assert not m.verificar_tres(tmp_path,'run01',r['sha256'],exigir_gate=True)
    (tmp_path/'run01-2'/'frametimes.csv').write_text('invalidado');assert not m.verificar_tres(tmp_path,'run01',r['sha256'])
