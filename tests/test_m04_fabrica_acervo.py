import pytest
from dc import fabrica_acervo as m
import json
def test_ler(tmp_path):
 p=tmp_path/'acervo_estado.json';d=dict(jogos=[dict(jogo='GOW',plataforma='PS2',arquivos=[dict(caminho='z',formatos=[]),dict(caminho='a',formatos=['vag'])])]);p.write_text(json.dumps(d));r=m.carregar(p,'gow');assert r['plataforma']=='PS2' and [x['caminho'] for x in r['arquivos']]==['a','z']
def test_schema(tmp_path):
 p=tmp_path/'a';p.write_text('{}')
 with pytest.raises(ValueError):m.carregar(p,'x')
def test_duplicado(tmp_path):
 p=tmp_path/'a';p.write_text('[{"jogo":"X"},{"jogo":"x"}]')
 with pytest.raises(ValueError):m.carregar(p,'x')
