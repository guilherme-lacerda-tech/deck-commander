import json
import pytest
from dc import empresa_worker as worker, empresa_lab as lab

def diff(name, old, new):
    return f'--- a/{name}\n+++ b/{name}\n@@ -1 +1 @@\n-{old}\n+{new}\n'

def test_patch_real(tmp_path):
    p=tmp_path/'alvo.py'; p.write_bytes(b'errado\n')
    info=worker._aplicar_patch_isolado(tmp_path,diff(p.name,'errado','correto'),{p.name},can_write=True)
    assert p.read_bytes()==b'correto\n' and info['before']!=info['after']

@pytest.mark.parametrize('name',['test_publico.py','conftest.py','../segredo.py'])
def test_patch_protects_tests_and_paths(tmp_path,name):
    with pytest.raises(PermissionError): worker._aplicar_patch_isolado(tmp_path,diff(name,'errado','correto'),{name},can_write=True)

def test_patch_permission(tmp_path):
    with pytest.raises(PermissionError): worker._aplicar_patch_isolado(tmp_path,diff('alvo.py','a','b'),{'alvo.py'},can_write=False)

def test_invalid_patch_not_applied(tmp_path):
    p=tmp_path/'alvo.py'; p.write_bytes(b'errado\n')
    with pytest.raises(ValueError): worker._aplicar_patch_isolado(tmp_path,diff(p.name,'nao existe','correto'),{p.name},can_write=True)
    assert p.read_bytes()==b'errado\n'

def test_migration_idempotent(tmp_path):
    fila={'produto':'SUSPENSO','tarefas':[{'id':'EV-019','estado':'CONCLUIDA','acao':'qualificacao_122','evidencias':[{'old':1}]}]}
    worker.migrar_lab(fila,tmp_path/'log'); worker.migrar_lab(fila,tmp_path/'log')
    assert len(fila['tarefas'])==1+len(lab.LAB_TASKS) and fila['tarefas'][0]['estado']=='BLOQUEADA'
    assert fila['tarefas'][0]['evidencias']==[{'old':1}]
    assert fila['tarefas'][0]['tipo_bloqueio']=='INTERNO'
    assert fila['produto']=='SUSPENSO'

def test_migration_refuses_active_product(tmp_path):
    with pytest.raises(RuntimeError): worker.migrar_lab({'produto':'ATIVO','tarefas':[]},tmp_path/'log')

def test_dispatch_uses_real_lab_hook(tmp_path,monkeypatch):
    p={'id':'B02','permissoes':['R','W']}
    monkeypatch.setattr(worker,'catalogo',lambda:{'perfis':[p]})
    called=[]
    def fake(task,profile,repo): called.append((task['id'],profile['id'])); return {'ok':True}
    monkeypatch.setattr(lab,'run_task',fake)
    assert worker.executar({'id':'EV-LAB-B02','acao':'prova_vertical_lab','responsavel':'B02'},tmp_path)['ok']
    assert called==[('EV-LAB-B02','B02')]

def test_legacy_certification_cannot_pass(tmp_path,monkeypatch):
    monkeypatch.setattr(worker,'catalogo',lambda:{'perfis':[{'id':'G01'}]})
    assert not worker.executar({'id':'EV-022','acao':'certificacao_final','responsavel':'G01'},tmp_path)['ok']


def test_reenfileirar_preserva_historico_e_so_mexe_em_falhas(tmp_path):
    """04/12: requalificação após corrigir o instrumento — a falha antiga fica no histórico, nada é apagado."""
    from dc import empresa_worker as W
    fila = {"tarefas": [{"id": "A", "estado": "FALHOU", "motivo": "limite", "tentativas": 2, "ultima_falha": {"file": "x"}},
                        {"id": "B", "estado": "CONCLUIDA", "tentativas": 1}]}
    assert W.reenfileirar(fila, ["A", "B"], "prova corrigida", tmp_path / "log") == ["A"]
    a, b = fila["tarefas"]
    assert a["estado"] == "PENDENTE" and a["tentativas"] == 0 and a["historico"][0]["motivo"] == "limite"
    assert b["estado"] == "CONCLUIDA"
