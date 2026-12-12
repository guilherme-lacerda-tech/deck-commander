import json
from types import SimpleNamespace
from dc.native import fila, produtividade_local as p

def test_status_nao_confunde_heartbeat_com_progresso(tmp_path, monkeypatch):
    base=tmp_path/'base'; (base/'estado').mkdir(parents=True)
    paths=SimpleNamespace(state=base/'estado')
    fila.pedir(paths,'op','ps3','trabalho',recurso_preferido='ollama')
    monkeypatch.setattr(p.time,'time',lambda:1000)
    result=p.atualizar(base,{'ollama':tmp_path})
    assert result['planejador_aberto']['geracao_aberta_de_tarefas_comprovada'] is False
    assert result['teste_60_minutos_aprovado'] is False
    assert result['fila_pendente'][0]['etapa']=='trabalho'
    assert json.loads((base/'autonomia-produtividade.json').read_text(encoding='utf8'))['at']==1000
