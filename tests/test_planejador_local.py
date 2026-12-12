import json
from pathlib import Path
from types import SimpleNamespace
from dc.native import fila, planejador_local as planner

def test_fila_vazia_cria_trabalho_uma_so_vez(tmp_path, monkeypatch):
    base=tmp_path/'base'; (base/'estado').mkdir(parents=True)
    repo=tmp_path/'repo'; (repo/'specs').mkdir(parents=True)
    slot=tmp_path/'slot'; (slot/'tests').mkdir(parents=True)
    (repo/'specs'/'a.md').write_text('spec')
    (slot/'tests'/'test_a.py').write_text('test')
    plan={'schema':'dc.backlog-local.v1','deadline_epoch':100,'tasks':[{'id':'AUTO-A','slot':'ollama','platform':'ps3','spec':'a.md','test':'tests/test_a.py','output':'dc/a.py','depends':None}]}
    (repo/'specs'/'backlog_operacao_local.json').write_text(json.dumps(plan))
    monkeypatch.setattr(planner,'REPO',repo)
    monkeypatch.setattr(planner,'BACKLOG',repo/'specs'/'backlog_operacao_local.json')
    assert planner.ciclo(base,{'ollama':slot},now=1)==['AUTO-A']
    assert planner.ciclo(base,{'ollama':slot},now=2)==[]
    assert len(fila.listar(SimpleNamespace(state=base/'estado')))==1
    assert planner.ciclo(base,{'ollama':slot},now=100)==[]

def test_indisponibilidade_de_slot_nao_cria_tarefa_errada(tmp_path, monkeypatch):
    plan={'schema':'dc.backlog-local.v1','deadline_epoch':100,'tasks':[{'id':'AUTO-A','slot':'ps4','platform':'ps4','spec':'a.md','test':'tests/test_a.py','output':'dc/a.py','depends':None}]}
    file=tmp_path/'backlog.json'; file.write_text(json.dumps(plan))
    monkeypatch.setattr(planner,'BACKLOG',file)
    assert planner.ciclo(tmp_path,{'ollama':tmp_path},now=1)==[]
