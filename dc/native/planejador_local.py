"""Desdobra backlog revisado na fila existente; nunca executa comandos de modelo."""
from __future__ import annotations
import json
import subprocess
import time
from pathlib import Path
from types import SimpleNamespace
from dc.native import fila

REPO = Path(__file__).resolve().parents[2]
BACKLOG = REPO / 'specs' / 'backlog_operacao_local.json'
MODELS = {'ollama':'ollama:qwen3-coder:30b', 'ps4':'ps4-27b'}

def ciclo(base: Path, slots: dict[str, Path], now=None):
    plan = json.loads(BACKLOG.read_text(encoding='utf-8'))
    if plan.get('schema') != 'dc.backlog-local.v1':
        raise ValueError('backlog inválido')
    if (time.time() if now is None else now) >= plan['deadline_epoch']:
        return []
    paths = SimpleNamespace(state=base / 'estado')
    rows = fila.listar(paths)
    # Só expande quando a correção base já passou: evita fila artificial e
    # cria oráculos determinísticos independentes para lacunas PPC concretas.
    if any(t.get('projeto') == 'operacao-autonoma' and t.get('etapa','').split('-r')[0] == 'AUTO-PS3-PPU-ORI-FIX' and t.get('estado') == fila.CONCLUIDA for t in rows):
        from dc.native import backlog_ppu_local
        plan['tasks'] += backlog_ppu_local.expandir(REPO,slots)
    if any(t.get('projeto') == 'operacao-autonoma' and t.get('etapa','').split('-r')[0] == 'AUTO-PS4-MEM-TYPES-FIX' and t.get('estado') == fila.CONCLUIDA for t in rows):
        from dc.native import backlog_ps4_local
        plan['tasks'] += backlog_ps4_local.expandir(REPO,slots)
    created = []
    for task in plan['tasks']:
        ident = task['id']; slot = task['slot']
        if slot not in MODELS or slot not in slots:
            continue
        if any(x.get('projeto') == 'operacao-autonoma' and x.get('etapa', '').split('-r')[0] == ident for x in rows):
            continue
        dep = task['depends']
        if dep:
            matching = [x for x in rows if x.get('projeto') == 'operacao-autonoma' and x.get('etapa', '').split('-r')[0] == dep and x.get('estado') == fila.CONCLUIDA]
            if not matching:
                continue
            previous = matching[-1]
            dependency_output = previous['orcamento']['saida']
            candidate = base / 'aprovados' / previous['id'] / dependency_output
            if not candidate.is_file():
                continue
            p = subprocess.run(['git','show','HEAD:' + dependency_output], cwd=REPO, capture_output=True, timeout=20)
            if p.returncode != 0 or p.stdout.replace(b'\r\n',b'\n') != candidate.read_bytes().replace(b'\r\n',b'\n'):
                continue
            if not (slots[slot] / dependency_output).is_file():
                continue
        spec = REPO / 'specs' / task['spec']
        test = slots[slot] / task['test']
        if not spec.is_file() or not test.is_file():
            continue
        context = task.get('context', [task['output']] if dep else [])
        if any(not (slots[slot] / name).is_file() for name in context):
            continue
        row = fila.pedir(paths, 'operacao-autonoma', task['platform'], ident, prioridade=100,
            max_tentativas=2, recurso_preferido=slot,
            criterios_aceite=['oráculo independente no WSL isolado', 'não declarar execução de jogo'],
            orcamento={'tipo':'ia_codigo','spec':str(spec),'oraculo':task['test'],
                      'saida':task['output'],'modelo':MODELS[slot], 'contexto':context,'timeout_s':2400})
        rows.append(row); created.append(ident)
    return created
