"""Amostra evidências reais; presença de processo não implica produtividade."""
from __future__ import annotations
import json
import time
from pathlib import Path
from types import SimpleNamespace
from dc.arquivo_json import gravar
from dc.native import fila

def _planejamento(base: Path) -> dict:
    p=base/'planejamento'/'planejamento.jsonl'; ev=[]
    if p.is_file():
        for line in p.read_text(encoding='utf-8').splitlines():
            try: ev.append(json.loads(line))
            except ValueError: pass
    cont={}
    for e in ev: cont[e.get('tipo')]=cont.get(e.get('tipo'),0)+1
    return {'eventos':cont,'ultimo':ev[-1] if ev else None,
            'geracao_aberta_de_tarefas_comprovada':cont.get('plano_enfileirado',0)>0}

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
    for slot in ('ollama','ps4','nuvem'):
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
      'planejador_aberto':_planejamento(base),
      'teste_60_minutos_aprovado':False,
      'aviso':'heartbeat não demonstra desenvolvimento; ver planejador_aberto.enfileirados e métricas passou=True'}
    gravar(base/'autonomia-produtividade.json',status)
    try: _status_md(base, status, metrics, rows, now)
    except Exception: pass  # painel é auxiliar; nunca derruba o worker
    try:
        from dc.native import relatorio_madrugada
        relatorio_madrugada.gerar(base, Path(__file__).resolve().parents[2], agora=now)
    except Exception: pass  # relatório é auxiliar; nunca derruba o worker
    with (base/'autonomia-produtividade.jsonl').open('a',encoding='utf8') as f:
        f.write(json.dumps(status,ensure_ascii=False,separators=(',',':'))+'\n')
    return status


def _status_md(base: Path, status: dict, metrics: list, rows: list, now: float) -> None:
    """STATUS_IAS.md legível: o que cada IA faz, quanto trabalhou, o que passou/falhou, por que está ociosa."""
    def hora(ts): return time.strftime('%d/%m %H:%M', time.localtime(ts)) if ts else '-'
    dia = now - 86400
    out = ['# STATUS DAS IAs LOCAIS', '', f'Gerado {hora(now)} pelo worker (sem Claude/Codex).', '']
    for w in status['workers']:
        lane = [m for m in metrics if m.get('equipamento') == w['slot'] and m.get('ts', 0) >= dia]
        ok = sum(1 for m in lane if m.get('passou')); seg = sum(m.get('inferencia_s') or 0 for m in lane)
        out += [f"## {w['slot']}", f"- tarefa atual: {(w['tarefa'] or {}).get('etapa') or 'nenhuma'}",
                f"- últimas 24 h: {len(lane)} inferências, {ok} aprovadas, {seg/60:.0f} min de inferência"]
        u = w.get('ultima_inferencia')
        if u: out.append(f"- última: {hora(u['ts'])} {u['etapa']} ({u['modelo']}) {'APROVADA' if u['passou'] else 'reprovada'}")
        if not w['tarefa']:
            pend = [t for t in status['fila_pendente'] if t.get('recurso') == w['slot']]
            out.append('- OCIOSO: ' + ('há tarefa pendente para este slot — investigar' if pend else 'sem tarefa pendente; aguardando o planejador'))
        out.append('')
    pl = status.get('planejador_aberto') or {}
    out += ['## Planejador aberto', f"- eventos: {pl.get('eventos')}", f"- último: {(pl.get('ultimo') or {}).get('tipo')} "
            f"{(pl.get('ultimo') or {}).get('etapa', '')} {((pl.get('ultimo') or {}).get('motivo') or '')[:200]}", '',
            '## Fila', f"- executando: {[t['etapa'] for t in status['fila_executando']]}",
            f"- pendentes: {[t['etapa'] for t in status['fila_pendente']]}", '',
            '## Aprovadas recentes']
    for m in sorted((m for m in metrics if m.get('passou')), key=lambda m: m['ts'])[-8:]:
        out.append(f"- {hora(m['ts'])} {m['etapa']} ({m['modelo']})")
    (base / 'STATUS_IAS.md').write_text('\n'.join(out) + '\n', encoding='utf-8')
