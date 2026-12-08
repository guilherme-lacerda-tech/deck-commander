import pytest
from dc import fabrica_ports_catalogo as m
from dc import ports_nativos
from types import SimpleNamespace
import json
def test_catalogo(tmp_path,monkeypatch):
 a=tmp_path/'global.json';a.write_text(json.dumps({'ports':[dict(id='x',jogo='God of War',console='ps2',repo='a/b',situacao='parcial',biblioteca=['gow1'],dump='autorizado'),dict(id='y',jogo='God of War',console='ps3',repo='c/d',situacao='serve')]}));monkeypatch.setattr(ports_nativos,'CATALOGO',a);c=tmp_path/'config';c.mkdir();r=m.candidatos(SimpleNamespace(config=c),'GOW1','PS2');assert r==[dict(id='x',jogo='God of War',console='ps2',repo='a/b',situacao='parcial',dump='autorizado')]
def test_sem_rede(monkeypatch):
 monkeypatch.setattr(ports_nativos,'catalogo',lambda p:[]);monkeypatch.setattr(ports_nativos,'releases',lambda *a:pytest.fail('rede'));assert m.candidatos(None,'GOW','PS2')==[]
def test_exato(monkeypatch):
 monkeypatch.setattr(ports_nativos,'catalogo',lambda p:[dict(id='x',jogo='God of War III',console='ps3',biblioteca=[])]);assert m.candidatos(None,'God of War','PS3')==[]
