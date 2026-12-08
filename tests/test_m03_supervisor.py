import json
from tools import supervisor_local as m
from dc.native import fila

def test_hourly(tmp_path,monkeypatch):
    monkeypatch.setattr(m,'BASE',tmp_path);(tmp_path/'acervo_caminhos.json').write_text(json.dumps(['D:/Games']));clock=['2026120721'];monkeypatch.setattr(m.time,'strftime',lambda fmt:clock[0]);tasks=[]
    monkeypatch.setattr(fila,'listar',lambda p:tasks)
    def pedir(p,projeto,edicao,etapa,**kw):tasks.append(dict(projeto=projeto,edicao=edicao,etapa=etapa,estado='PENDENTE',orcamento=kw['orcamento']))
    monkeypatch.setattr(fila,'pedir',pedir);m.garantir_varredura_acervo();m.garantir_varredura_acervo();assert len(tasks)==1;tasks[0]['estado']='CONCLUIDA';m.garantir_varredura_acervo();assert len(tasks)==1;clock[0]='2026120722';m.garantir_varredura_acervo();assert len(tasks)==2;assert tasks[1]['orcamento']['argv'][0:3]==['python','-m','dc.acervo']

def test_missing_config(tmp_path,monkeypatch):
    monkeypatch.setattr(m,'BASE',tmp_path);monkeypatch.setattr(fila,'pedir',lambda *a,**k: (_ for _ in ()).throw(AssertionError()));m.garantir_varredura_acervo()
