"""Escolha de slot/modelo por implementações aprovadas por hora de inferência (medido, não por parâmetros).

Fonte: metricas.jsonl (tipo ia_local). Para cada braço (modelo, fase) onde fase é "inicial" (1ª tentativa) ou
"reparo" (refação -rN herdando erro), estima-se p = P(aprovar) com prior Beta(1, 9) e t = horas médias por
inferência. Valor = p / t (aprovações por hora). Amostragem de Thompson: braços pouco testados ainda são
explorados, braços comprovadamente ruins param de receber trabalho.

Medição em 12/12 (histórico inteiro): o reparo pelo qwen3-coder:30b aprovou 3 de ~344 (≈1%) e consumia a maior
parte do tempo do notebook; a nuvem aprovou 22/28 reparos. Por isso o reparo deixou de ser uma rotação fixa.

Braços disponíveis por slot: <base>/roteador.json {"ollama": ["ollama:qwen3-coder:30b", ...]} (opcional).
"""
from __future__ import annotations

import json
import random
import re
import time
from pathlib import Path

PADRAO = {"ollama": ["ollama:qwen3-coder:30b"], "ps4": ["ps4-27b"], "nuvem": ["nuvem:auto"]}
PRIOR_OK, PRIOR_FALHA = 1.0, 9.0
PISO = 0.03  # abaixo de 3% de chance estimada (com ≥ 30 amostras) o braço não recebe esse tipo de tarefa
JANELA_S = 14 * 24 * 3600


def fase(etapa: str) -> str:
    return "reparo" if re.search(r"-r\d+$", etapa or "") else "inicial"


def bracos(base: Path) -> dict[str, list[str]]:
    try:
        cfg = json.loads((base / "roteador.json").read_text("utf-8"))
        return {k: list(v) for k, v in cfg.items() if isinstance(v, list) and v}
    except (OSError, ValueError):
        return dict(PADRAO)


def estatisticas(base: Path, agora: float | None = None) -> dict[tuple[str, str], dict]:
    agora = agora or time.time()
    est: dict[tuple[str, str], dict] = {}
    try:
        linhas = (base / "metricas.jsonl").read_text("utf-8").splitlines()
    except OSError:
        linhas = []
    for linha in linhas:
        if '"ia_local"' not in linha:
            continue
        try:
            m = json.loads(linha)
        except ValueError:
            continue
        if m.get("ts", 0) < agora - JANELA_S or not m.get("modelo"):
            continue
        e = est.setdefault((m["modelo"], fase(m.get("etapa", ""))), {"n": 0, "ok": 0, "seg": 0.0})
        e["n"] += 1
        e["ok"] += bool(m.get("passou"))
        e["seg"] += float(m.get("inferencia_s") or m.get("duracao_s") or 0)
    return est


def _valor(e: dict | None, rng: random.Random | None) -> tuple[float, float]:
    e = e or {"n": 0, "ok": 0, "seg": 0.0}
    a, b = PRIOR_OK + e["ok"], PRIOR_FALHA + e["n"] - e["ok"]
    p = rng.betavariate(a, b) if rng else a / (a + b)
    horas = max((e["seg"] / e["n"]) if e["n"] else 600.0, 30.0) / 3600
    return p / horas, a / (a + b)


def escolher(base: Path, livres: list[str], etapa: str = "", *, excluir_modelo: str | None = None,
             rng: random.Random | None = None) -> tuple[str, str] | None:
    """(slot, modelo) de maior valor esperado entre os slots livres; None se nenhum vale a pena."""
    est = estatisticas(base)
    f = fase(etapa)
    rng = rng if rng is not None else random.Random()
    cands = []
    for slot in livres:
        for modelo in bracos(base).get(slot, PADRAO.get(slot, [])):
            e = est.get((modelo, f))
            v, media = _valor(e, rng)
            if e and e["n"] >= 30 and media < PISO:
                continue  # comprovadamente improdutivo nesse tipo de tarefa
            cands.append((v, slot, modelo))
    outros = [c for c in cands if c[2] != excluir_modelo]
    cands = outros or cands  # reparo evita o modelo que acabou de falhar, se houver alternativa viável
    melhor = max(cands, default=None)
    return (melhor[1], melhor[2]) if melhor else None


def resumo(base: Path) -> list[dict]:
    out = []
    for (modelo, f), e in sorted(estatisticas(base).items()):
        v, media = _valor(e, None)
        out.append({"modelo": modelo, "fase": f, "n": e["n"], "ok": e["ok"], "p": round(media, 3),
                    "aprov_por_hora": round(v, 2), "bloqueado": e["n"] >= 30 and media < PISO})
    return out
