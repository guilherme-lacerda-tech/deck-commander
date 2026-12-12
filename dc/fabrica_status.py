"""/fabrica no bot: acompanhamento da fábrica (IAs, CI, ports do Codex, Commander Remaster) sem abrir logs.

O PC (worker das IAs) envia um resumo para <state>/fabrica_status.json a cada ~10 min (dc.native.status_deck).
Aqui só se lê e formata; nada é executado.
"""
from __future__ import annotations

import json
import time
from pathlib import Path


def texto(state_dir: Path, agora: float | None = None) -> str:
    agora = agora or time.time()
    try:
        s = json.loads((Path(state_dir) / "fabrica_status.json").read_text("utf-8"))
    except (OSError, ValueError):
        return "🏭 Fábrica: ainda sem resumo do PC (o worker das IAs envia a cada ~10 min quando o PC está ligado)."
    idade = (agora - s.get("ts", 0)) / 60
    out = [f"🏭 Fábrica — resumo de {idade:.0f} min atrás" + (" ⚠️ PC sem enviar há mais de 30 min" if idade > 30 else "")]
    for ia in s.get("ias", []):
        out.append(f"• {ia['slot']}: {ia['ok_24h']}/{ia['n_24h']} aprovadas em 24 h" + (f" — agora: {ia['atual']}" if ia.get("atual") else " — ociosa"))
    ci = s.get("ci") or {}
    if ci:
        out.append(f"🧪 CI {ci.get('commit', '')[:7]}: " + ("✅ tudo passou" if ci.get("rc") == 0 else f"❌ {len(ci.get('falhas', []))} falhas"))
    pl = s.get("planejador") or {}
    if pl:
        out.append(f"🧭 Planejador: {pl.get('pendentes', 0)} critérios pendentes · último: {pl.get('ultimo', '-')}")
    ports = s.get("ports") or []
    out.append("🎮 Remaster: " + ("nenhum build entregue pelo Codex ainda" if not ports else ""))
    for p in ports:
        linha = f"  - {p['id']}: {p['estado']}"
        if p.get("fps") is not None:
            linha += f" · {p['fps']:.0f} FPS (1% low {p.get('low1') or 0:.0f})"
        if p.get("aprovada"):
            linha += f" · otimização aprovada: {p['aprovada']}"
        out.append(linha)
    return "\n".join(out)
