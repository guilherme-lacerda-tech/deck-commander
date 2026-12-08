"""Aceitação pós-publicação; NÃO é oráculo de tarefa individual."""
import json
from dc import fabrica, fabrica_executar_v3, fabrica_inspecao
import pytest


def test_entrypoint_gow1(tmp_path,capsys):
    etapas=[dict(id='texturas_hd',depende=[],fingerprint='tex-v1'),
            dict(id='gs_config',depende=['texturas_hd'],fingerprint='gs-v1'),
            dict(id='gate_deck',depende=['gs_config'],fingerprint='gate-v1')]
    p=tmp_path/'plano.json';p.write_text(json.dumps(dict(jogo='gow1',etapas=etapas)),encoding='utf8')
    c=tmp_path/'checkpoint.json'
    perfil=dict(jogo='gow1',plataforma='ps2',serial='SCUS_973.99',escala=2,texturas='workspace/tex',gs='pcsx2')
    cfg=dict(texturas_hd={},gs_config={},gate_deck=dict(log='fake.csv',metadados=dict(deck_fisico=False)))
    def forbidden(*a,**kw):pytest.fail('efeito em dry-run')
    args=['executar','gow1','--ate','gate_deck','--plano',str(p),'--checkpoint',str(c),'--dry-run']
    assert fabrica.main(args,perfil=perfil,config=cfg,evidenciar=forbidden,verificar=lambda *a:False,apis={k:forbidden for k in cfg})==0
    assert json.loads(capsys.readouterr().out)==[dict(id=e['id'],estado='executar') for e in etapas]
    assert not c.exists()
    # CLI convencional sem injeção também planeja; não ganha autorização implícita.
    assert fabrica.main(args)==0
    assert json.loads(capsys.readouterr().out)==[dict(id=e['id'],estado='executar') for e in etapas]
    assert fabrica.main(args[:-1])==2 and not c.exists()


def test_preserva_inspecao(monkeypatch,capsys):
    monkeypatch.setattr(fabrica_inspecao,'inspecionar',lambda p:dict(codigo=3,resultado={'erro':'pendente'}))
    assert fabrica.main(['inspecionar','x'])==3
    assert json.loads(capsys.readouterr().out)=={'erro':'pendente'}
