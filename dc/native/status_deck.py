"""Envia ao Deck o resumo da fábrica que o /fabrica do bot mostra (a cada ~10 min, só se mudou)."""
from __future__ import annotations

import json
import time
from pathlib import Path
from types import SimpleNamespace

INTERVALO_S = 600
_ultimo = {"ts": 0.0, "hash": None}


def montar(base: Path, agora: float | None = None) -> dict:
    agora = agora or time.time()
    from dc.native import fila, remaster_fabrica
    rows = fila.listar(SimpleNamespace(state=base / "estado"))
    met = []
    try:
        for l in (base / "metricas.jsonl").read_text("utf-8").splitlines()[-3000:]:
            if '"ia_local"' in l:
                m = json.loads(l)
                if m.get("ts", 0) >= agora - 86400:
                    met.append(m)
    except (OSError, ValueError):
        pass
    ias = []
    for slot in ("ollama", "ps4", "nuvem"):
        lane = [m for m in met if m.get("equipamento") == slot]
        atual = next((t.get("etapa") for t in rows if t.get("recurso_preferido") == slot and t["estado"] == fila.EM_EXECUCAO), None)
        ias.append({"slot": slot, "n_24h": len(lane), "ok_24h": sum(1 for m in lane if m.get("passou")), "atual": atual})
    try:
        ci = json.loads((base / "ci" / "ultima_suite.json").read_text("utf-8"))
    except (OSError, ValueError):
        ci = None
    pend = sum(1 for t in rows if t["estado"] == fila.PENDENTE)
    try:
        ult = json.loads((base / "planejamento" / "planejamento.jsonl").read_text("utf-8").splitlines()[-1])
        ultimo = f"{ult.get('tipo')} {ult.get('etapa') or ult.get('necessidade') or ''}".strip()
    except (OSError, ValueError, IndexError):
        ultimo = "-"
    ports = []
    for p in remaster_fabrica.carregar(base):
        ref = remaster_fabrica.resumo_bench(p["variantes"][0]["bench"]) or {}
        ports.append({"id": p["id"], "estado": p["estado"], "fps": ref.get("fps"), "low1": ref.get("low1"),
                      "aprovada": p.get("aprovada")})
    return {"ts": agora, "ias": ias, "ci": ci and {"commit": ci.get("commit"), "rc": ci.get("rc"), "falhas": ci.get("falhas", [])},
            "planejador": {"pendentes": pend, "ultimo": ultimo}, "ports": ports}


def ciclo(base: Path, ssh=None, agora: float | None = None) -> bool:
    agora = agora or time.time()
    if agora - _ultimo["ts"] < INTERVALO_S:
        return False
    from dc.native import ci
    h = ci.host()
    if not h:
        return False
    _ultimo["ts"] = agora  # antes de montar: ciclos concorrentes não enviam em dobro
    s = montar(base, agora)
    chave = json.dumps({k: v for k, v in s.items() if k != "ts"}, sort_keys=True)
    if chave == _ultimo["hash"]:
        return False
    try:
        r = (ssh or ci._ssh)(h, "mkdir -p ~/.local/state/deck-commander && cat > ~/.local/state/deck-commander/fabrica_status.json",
                             entrada=json.dumps(s, ensure_ascii=False).encode(), timeout=30)
    except Exception:  # noqa: BLE001 - Deck desligado/fora da rede: tenta no próximo ciclo
        return False
    if r.returncode == 0:
        _ultimo["hash"] = chave
        return True
    return False
