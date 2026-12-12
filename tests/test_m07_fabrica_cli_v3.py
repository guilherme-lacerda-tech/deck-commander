import struct as s
import pytest
from dc import fabrica_cli_v3 as m
import json
from dc import fabrica_executar_v3

def test_legado(monkeypatch):
    calls=[]
    def legacy(args):calls.append(args);return 7
    for a in [['plano','gow1'],['inspecionar','x'],['relatorio','--fila','q']]:
        assert m.main(a,legado=legacy)==7
    assert calls==[['plano','gow1'],['inspecionar','x'],['relatorio','--fila','q']]
    assert m.main(['plano','gow1'])==2

def test_gow1_dry_run(tmp_path,capsys):
    # Plano sintético, não contém binários de jogo.
    etapas=[dict(id='texturas_hd',depende=[],fingerprint='tex-v1'),dict(id='gs_config',depende=['texturas_hd'],fingerprint='gs-v1'),dict(id='gate_deck',depende=['gs_config'],fingerprint='gate-v1')]
    p=tmp_path/'plano.json';p.write_text(json.dumps(dict(jogo='gow1',etapas=etapas)),encoding='utf8')
    checkpoint=tmp_path/'checkpoint.json'
    perfil=dict(jogo='gow1',plataforma='ps2',serial='SCUS_973.99',escala=2,texturas='workspace/tex',gs='pcsx2')
    config=dict(texturas_hd={},gs_config={},gate_deck=dict(log='fake.csv',metadados=dict(deck_fisico=False)))
    def forbidden(*a,**kw):pytest.fail('efeito em dry-run')
    apis={k:forbidden for k in config}
    args=['executar','gow1','--ate','gate_deck','--plano',str(p),'--checkpoint',str(checkpoint),'--dry-run']
    assert m.main(args,perfil=perfil,config=config,evidenciar=forbidden,verificar=lambda *a:False,apis=apis)==0
    assert json.loads(capsys.readouterr().out)==[dict(id=e['id'],estado='executar') for e in etapas]
    assert not checkpoint.exists()
    # Sem --dry-run e sem injeção confiável, o CLI já existente recusa.
    assert m.main(args[:-1])==2 and not checkpoint.exists()

def test_encaminhamento(monkeypatch):
    seen=[]; monkeypatch.setattr(fabrica_executar_v3,'main',lambda args,**kw:seen.append((args,kw)) or 4)
    p={'jogo':'gow1'};cfg={};ev=lambda *a:None;ver=lambda *a:False;apis={}
    assert m.main(['executar','gow1'],perfil=p,config=cfg,evidenciar=ev,verificar=ver,apis=apis)==4
    assert seen==[(['gow1'],dict(perfil=p,config=cfg,evidenciar=ev,verificar=ver,apis=apis))]
