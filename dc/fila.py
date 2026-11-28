"""Fila de downloads legível e com prioridade (2.0 §21, melhoria aprovada 8).

A ordem é a do próprio qBittorrent (campo "priority": 1 = primeiro da fila; 0 = fora da fila, ex. já concluído).
Prioridade muda pelo bot (/prioriza, /pausar, /retomar, /cancelar) e pelas frases "prioriza X", "pausa X".
"""
from __future__ import annotations

import re
import unicodedata

ESTADOS = {"downloading": "baixando", "forcedDL": "baixando", "metaDL": "buscando dados", "stalledDL": "sem fontes agora",
           "queuedDL": "na fila", "pausedDL": "pausado", "stoppedDL": "pausado", "checkingDL": "conferindo",
           "uploading": "concluído", "stalledUP": "concluído", "pausedUP": "concluído", "stoppedUP": "concluído",
           "queuedUP": "concluído", "forcedUP": "concluído", "error": "erro", "missingFiles": "arquivos sumiram",
           "moving": "movendo"}


def _sa(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", (s or "").lower()) if unicodedata.category(c) != "Mn")


def ordenar(ts: list[dict]) -> list[dict]:
    """Não concluídos pela posição na fila (1 primeiro); concluídos no fim."""
    return sorted(ts, key=lambda t: ((t.get("progress") or 0) >= 1, t.get("priority") or 10**6, t.get("name", "")))


def _eta(seg) -> str:
    if not isinstance(seg, (int, float)) or seg <= 0 or seg >= 8640000:
        return ""
    return f" · ~{int(seg // 3600)} h {int(seg % 3600 // 60)} min" if seg >= 3600 else f" · ~{max(1, int(seg // 60))} min"


def texto(ts: list[dict]) -> str:
    if not ts:
        return "Fila vazia."
    ativos = [t for t in ordenar(ts) if (t.get("progress") or 0) < 1]
    feitos = len(ts) - len(ativos)
    if not ativos:
        return f"Nada baixando. {feitos} download(s) concluído(s)."
    linhas = ["Downloads, na ordem:"]
    for i, t in enumerate(ativos, 1):
        est = ESTADOS.get(t.get("state", ""), t.get("state", ""))
        linhas.append(f"{i}. {t['name'][:50]} — {(t.get('progress') or 0) * 100:.0f}% {est}{_eta(t.get('eta'))}")
    linhas.append(("\n" + f"{feitos} concluído(s). " if feitos else "\n") + "/prioriza <nome> passa um para o primeiro lugar.")
    return "\n".join(linhas)


def achar(ts: list[dict], nome: str) -> list[dict]:
    ws = re.findall(r"[a-z0-9]+", _sa(nome))
    return [t for t in ts if ws and all(w in _sa(t.get("name", "")) for w in ws)]
