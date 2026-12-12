import json
from types import SimpleNamespace
from dc.native import worker_ia as m

def test_tempo_real(tmp_path,monkeypatch):
    cfg=m.Config(tmp_path,{'cpu':tmp_path});t={'id':'x','etapa':'acervo','orcamento':{'tipo':'deterministico','argv':['python','-m','dc.acervo'],'timeout_s':900}};monkeypatch.setattr(m.fila,'reservar',lambda *a,**k:t);calls=[];monkeypatch.setattr(m.fila,'concluir',lambda *a: calls.append('ok'));monkeypatch.setattr(m.fila,'falhar',lambda *a: calls.append('falhou'));ticks=iter([10.,12.5]);monkeypatch.setattr(m.time,'monotonic',lambda:next(ticks));r=m.rodada(cfg,'cpu',chamar=lambda *a:None,rodar=lambda *a,**k:SimpleNamespace(returncode=0,stderr='',stdout=''));assert r['estado']=='concluida' and calls==['ok'];v=json.loads((tmp_path/'metricas.jsonl').read_text());assert v['duracao_s']==2.5 and v['tipo']=='deterministico' and v['inferencia_s'] is None

def test_command_invalid(tmp_path,monkeypatch):
    cfg=m.Config(tmp_path,{'cpu':tmp_path});t={'id':'x','orcamento':{'tipo':'deterministico','argv':['bad','-m','dc.acervo']}};monkeypatch.setattr(m.fila,'reservar',lambda *a,**k:t);called=[];monkeypatch.setattr(m.fila,'falhar',lambda *a:called.append(True));r=m.rodada(cfg,'cpu',chamar=lambda *a:None,rodar=lambda *a,**k: (_ for _ in ()).throw(AssertionError()));assert r['estado']=='falhou' and called==[True] and not (tmp_path/'metricas.jsonl').exists()
