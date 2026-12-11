"""Amostra evidências reais; presença de processo não implica produtividade."""
from __future__ import annotations
import json
import time
from pathlib import Path
from types import SimpleNamespace
from dc.arquivo_json import gravar
from dc.native import fila

def atualizar(base: Path, slots: dict[str, Path]):
    now=time.time(); rows=fila.listar(SimpleNamespace(state=base/'estado'))
    active=[{'id':t['id'],'etapa':t['etapa'],'worker':t['worker'],'atualizado_em':t.get('atualizado_em')} for t in rows if t['estado']==fila.EM_EXECUCAO]
    pending=[{'id':t['id'],'etapa':t['etapa'],'recurso':t.get('recurso_preferido')} for t in rows if t['estado']==fila.PENDENTE]
    metrics=[]; path=base/'metricas.jsonl'
    if path.is_file():
        with path.open(encoding='utf-8') as f:
            for line in f:
                try: item=json.loads(line)
                except (ValueError,TypeError): continue
                if item.get('tipo')=='ia_local': metrics.append(item)
    lanes=[]
    for slot in ('ollama','ps4'):
        lane=[m for m in metrics if m.get('equipamento')==slot]
        last=max(lane,key=lambda m:m.get('ts',0)) if lane else None
        running=next((x for x in active if x.get('worker')=='worker_ia:'+slot),None)
        lanes.append({'slot':slot,'configurado':slot in slots,'tarefa':running,
          'ultima_inferencia':{k:last.get(k) for k in ('ts','etapa','modelo','backend','passou','inferencia_s')} if last else None,
          'tempo_desde_ultimo_resultado_s':round(now-last['ts']) if last and not running else None,
          'nota':'tempo desde resultado não mede ociosidade real' if last and not running else None})
    backlog=Path(__file__).resolve().parents[2]/'specs'/'backlog_operacao_local.json'
    plan=json.loads(backlog.read_text(encoding='utf8'))
    dynamic=[{'etapa':t['etapa'],'estado':t['estado'],'tentativas':t['tentativas']} for t in rows if t.get('projeto')=='operacao-autonoma' and t.get('etapa','').startswith('DYN-')]
    status={'schema':'dc.produtividade-local.v1','at':now,'workers':lanes,'fila_executando':active,
      'fila_pendente':pending,'backlog_cadastrado':len(plan.get('tasks',[])),
      'tarefas_dinamicas':dynamic,
      'geracao_aberta_de_tarefas_comprovada':False,'teste_60_minutos_aprovado':False,
      'aviso':'expansão limitada a três instruções PPC e uma correção de memória PS4; heartbeat não demonstra desenvolvimento contínuo'}
    gravar(base/'autonomia-produtividade.json',status)
    with (base/'autonomia-produtividade.jsonl').open('a',encoding='utf8') as f:
        f.write(json.dumps(status,ensure_ascii=False,separators=(',',':'))+'\n')
    return status
