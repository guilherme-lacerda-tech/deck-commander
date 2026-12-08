import pytest
from dc import fabrica as m
import json
from dc import fabrica_inspecao,fabrica_plano
def test_plano_e2e(tmp_path,monkeypatch,capsys):
 p=tmp_path/'acervo_estado.json';p.write_text(json.dumps(dict(jogos=[dict(jogo='X',plataforma='PS4',arquivos=[dict(caminho='b.pkg',formatos=['ps4_pkg'])])])));original=fabrica_plano.planejar;monkeypatch.setattr(fabrica_plano,'planejar',lambda a:original(a,identificar=lambda x:[],disponivel=lambda x:True));assert m.main(['plano','X','--acervo',str(p)])==0;r=json.loads(capsys.readouterr().out);assert r['politica']=='preservar_otimizar_60fps' and r['arquivos'][0]['ferramentas']==['dc.ps4_pkg_resumo']
def test_inspecao(monkeypatch,capsys):
 monkeypatch.setattr(fabrica_inspecao,'inspecionar',lambda p:dict(codigo=3,resultado={'erro':'pendente'}));assert m.main(['inspecionar','x'])==3;assert json.loads(capsys.readouterr().out)=={'erro':'pendente'}
def test_report(tmp_path):
 f,q,d=tmp_path/'f',tmp_path/'q',tmp_path/'r.html';f.write_text('[]');assert m.main(['relatorio','--fila',str(f),'--metricas',str(q),'--destino',str(d)])==0 and d.exists();assert m.main(['plano','X','--acervo',str(q)])==2
