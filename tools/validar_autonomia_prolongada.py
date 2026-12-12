"""Validação prolongada da operação local (roda sem Claude/Codex; não chama nenhum modelo).

Amostra a fila a cada minuto e, ao fim, calcula veredito por cenário com evidência objetiva:
  A aprovação libera trabalho seguinte    B/K reprovação gera correção     C/I fila vazia -> planejamento local
  G tarefas sucessivas sem humano         H integração publicada (commit)  L bloqueio não para a plataforma
  N ociosidade com trabalho disponível    P nenhuma chamada a Claude/Codex (gateway local só)
Uso: python -m tools.validar_autonomia_prolongada [--minutos 120]
"""
from __future__ import annotations

import argparse
import json
import subprocess
import time
from pathlib import Path
from types import SimpleNamespace

from dc.arquivo_json import gravar
from dc.native import fila

BASE = Path(r"C:\dev\dc-consolida\work\retomada-local")
REPO = Path(__file__).resolve().parents[1]


def _jsonl(p: Path, desde: float) -> list[dict]:
    out = []
    if p.is_file():
        for linha in p.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                x = json.loads(linha)
            except ValueError:
                continue
            if x.get("ts", 0) >= desde:
                out.append(x)
    return out


def _amostra(paths) -> dict:
    rows = fila.listar(paths)
    ativos = {t["worker"].split(":")[-1] for t in rows if t["estado"] == fila.EM_EXECUCAO and t.get("worker")}
    pend = {}
    for t in rows:
        if t["estado"] == fila.PENDENTE:
            pend[t.get("recurso_preferido")] = pend.get(t.get("recurso_preferido"), 0) + 1
    return {"at": time.time(), "ativos": sorted(ativos), "pendentes": pend, "total": len(rows)}


def veredito(inicio: float, fim: float, amostras: list[dict]) -> dict:
    met = [m for m in _jsonl(BASE / "metricas.jsonl", inicio) if m.get("ts", 0) <= fim and m.get("tipo") == "ia_local"]
    plan = [e for e in _jsonl(BASE / "planejamento" / "planejamento.jsonl", inicio) if e.get("ts", 0) <= fim]
    log = subprocess.run(["git", "log", f"--since=@{int(inicio)}", "--format=%s"], cwd=REPO,
                         capture_output=True, text=True, timeout=30).stdout.splitlines()
    rows = fila.listar(SimpleNamespace(state=BASE / "estado"))
    aprov = [m for m in met if m.get("passou")]
    reprov = [m for m in met if not m.get("passou")]
    enfileirados = [e for e in plan if e.get("tipo") == "plano_enfileirado"]
    corrigidas = [t for t in rows if t.get("atualizado_em", 0) >= inicio and t["estado"] == fila.CONCLUIDA
                  and (t.get("tentativas", 0) > 0 or "-r" in t["etapa"])]
    # N: minutos em que um slot estava parado havendo tarefa pendente para ele
    ociosos = {}
    for a in amostras:
        for slot, n in a["pendentes"].items():
            if n and slot not in a["ativos"]:
                ociosos[slot] = ociosos.get(slot, 0) + 1
    por_slot = {}
    for m in met:
        s = por_slot.setdefault(m.get("equipamento"), {"inferencias": 0, "aprovadas": 0, "segundos": 0.0})
        s["inferencias"] += 1; s["aprovadas"] += bool(m.get("passou")); s["segundos"] += m.get("inferencia_s") or 0
    cen = {
        "A_aprovacao_libera_proxima": "COMPROVADO" if aprov and enfileirados and
            any(e["ts"] > min(x["ts"] for x in aprov) for e in enfileirados) else "NAO_OBSERVADO",
        "B_K_reprovacao_gera_correcao": "COMPROVADO" if corrigidas else ("PARCIAL" if reprov else "NAO_OBSERVADO"),
        "C_I_fila_vazia_planeja_localmente": "COMPROVADO" if enfileirados else "NAO_OBSERVADO",
        "G_tarefas_sucessivas": "COMPROVADO" if len(aprov) >= 2 else "NAO_OBSERVADO",
        "H_integracao_publicada": "COMPROVADO" if any(s.startswith("Publica PLAN-") for s in log) else "NAO_OBSERVADO",
        "L_bloqueio_nao_para_plataforma": "COMPROVADO" if any(e.get("tipo") in ("plano_inviavel",) for e in plan)
            and enfileirados and enfileirados[-1]["ts"] > max(e["ts"] for e in plan if e.get("tipo") == "plano_inviavel")
            else "NAO_OBSERVADO",
        "N_ociosidade_com_trabalho_min": ociosos,
        "P_sem_claude_codex": "COMPROVADO_PELO_DESENHO: worker/planejador só chamam 127.0.0.1:8091 (Ollama/Garlic)",
    }
    return {"inferencias": len(met), "aprovadas": len(aprov), "reprovadas": len(reprov), "por_slot": por_slot,
            "planos": {t: sum(1 for e in plan if e.get("tipo") == t) for t in {e.get("tipo") for e in plan}},
            "commits": log, "cenarios": cen,
            "nao_cobre": ["D falha induzida de worker", "E/M reinício durante o teste", "F fechamento do Claude (verificar pela hora)",
                          "J/O sandbox (cobertos por tests/test_native_sandbox_probe.py)", "gameplay/FPS"]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutos", type=float, default=120)
    a = ap.parse_args(argv)
    inicio = time.time(); fim = inicio + a.minutos * 60
    rel = BASE / f"validacao-autonomia-{int(inicio)}.json"
    paths = SimpleNamespace(state=BASE / "estado")
    amostras = []
    while True:
        try:
            amostras.append(_amostra(paths))
        except Exception as e:  # noqa: BLE001 - leitura concorrente da fila; tenta no próximo minuto
            amostras.append({"at": time.time(), "erro": repr(e), "ativos": [], "pendentes": {}})
        agora = time.time()
        r = {"schema": "dc.validacao-autonomia.v1", "inicio": inicio, "previsto_fim": fim, "at": agora,
             "estado": "EM_ANDAMENTO" if agora < fim else "CONCLUIDO", "amostras": len(amostras)}
        if agora >= fim:
            r.update(veredito(inicio, fim, amostras))
        gravar(rel, r)
        if agora >= fim:
            print(rel, flush=True)
            return 0
        time.sleep(min(60, max(1, fim - agora)))


if __name__ == "__main__":
    raise SystemExit(main())
