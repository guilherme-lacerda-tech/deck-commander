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


AGRUPAR_S = 2 * 3600  # não urgentes: no máximo um resumo a cada 2 h


def notificar(bot, agora: float | None = None) -> None:
    """Laço de manutenção do bot: urgentes na hora; o resto agrupado (sem spam de microtarefas)."""
    agora = agora or time.time()
    chat = bot.cfg.get("notify_chat")
    if not chat:
        return
    st = Path(bot.paths.state)
    f = st / "fabrica_avisos.jsonl"
    marca = st / "fabrica_avisos.ultimo_resumo"
    if not f.is_file() or f.stat().st_size == 0:
        return
    avisos = []
    for linha in f.read_text("utf-8").splitlines():
        try:
            avisos.append(json.loads(linha))
        except ValueError:
            pass
    with (st / "avisos_historico.jsonl").open("a", encoding="utf-8") as h:  # app/web leem daqui (/v1/web/avisos)
        for a in avisos:
            h.write(json.dumps({"ts": a.get("ts") or agora} | a, ensure_ascii=False) + "\n")
    urgentes = [a for a in avisos if a.get("urgente")]
    resto = [a for a in avisos if not a.get("urgente")]
    try:
        ultimo = float(marca.read_text())
    except (OSError, ValueError):
        ultimo = 0.0
    for a in urgentes:
        bot.send(chat, "🚨 " + a.get("texto", ""))
    if resto and agora - ultimo >= AGRUPAR_S:
        linhas = [f"• {a.get('texto', '')}" for a in resto[-15:]]
        extra = f"\n(+{len(resto) - 15} anteriores)" if len(resto) > 15 else ""
        bot.send(chat, "🏭 Fábrica — resumo\n" + "\n".join(linhas) + extra)
        marca.write_text(str(agora))
        resto = []
    f.write_text("".join(json.dumps(a, ensure_ascii=False) + "\n" for a in resto), "utf-8")
