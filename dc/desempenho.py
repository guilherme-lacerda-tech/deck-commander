"""Smart Performance — o que o sistema aprendeu de cada jogo (2.0 §12, §38).

Junta o que já existe (auto-ajuste em state/autotune.json, TDP recomendado, histórico de partidas em
state/perf/<jogo>.json) e acrescenta a VERSÃO DO EMULADOR em cada partida, para apontar regressão depois de uma
atualização: média de FPS da versão nova x versão anterior, só com 2+ partidas de cada lado (uma partida ruim não
é tendência — histerese pedida no §12). Nada é ajustado aqui; o auto-ajuste continua sendo quem muda qualidade.
"""
from __future__ import annotations

import json
from pathlib import Path

from .arquivo_json import ler

EMULADOR_DO_CONSOLE = {"ps2": "PCSX2", "psx": "DuckStation", "psp": "PPSSPP", "gc": "Dolphin", "wii": "Dolphin",
                       "nds": "melonDS", "3ds": "Azahar", "wiiu": "Cemu", "ps3": "RPCS3", "switch": "Ryujinx"}


def versao_emulador(paths, console: str | None) -> str | None:
    nome = EMULADOR_DO_CONSOLE.get(console or "", "RetroArch")
    v = ler(paths.data / "guardiao" / "estado.json", {}).get(nome, {}).get("versao")
    return f"{nome}:{v[:12]}" if v else None


def historico(paths, game_id: str) -> list[dict]:
    try:
        return json.loads((paths.state / "perf" / f"{game_id}.json").read_text("utf-8"))
    except (OSError, ValueError):
        return []


def regressao(hist: list[dict], minimo: int = 2, queda: float = 0.15) -> str | None:
    """Compara as partidas da versão mais nova do emulador com as da anterior (mesmo jogo)."""
    com_v = [h for h in hist if h.get("emulador") and h.get("fps_avg")]
    if not com_v:
        return None
    atual = com_v[-1]["emulador"]
    novas = [h["fps_avg"] for h in com_v if h["emulador"] == atual]
    antes = [h for h in com_v if h["emulador"] != atual]
    if not antes or len(novas) < minimo:
        return None
    anterior = antes[-1]["emulador"]
    velhas = [h["fps_avg"] for h in antes if h["emulador"] == anterior]
    if len(velhas) < minimo:
        return None
    m_novo, m_velho = sum(novas) / len(novas), sum(velhas) / len(velhas)
    if m_novo < m_velho * (1 - queda):
        return (f"depois da atualização do emulador o FPS médio caiu de {m_velho:.0f} para {m_novo:.0f} "
                f"({len(velhas)} x {len(novas)} partidas). /emulador voltar {atual.split(':')[0].lower()} desfaz.")
    return None


def texto(paths, game_id: str, titulo: str, console: str | None) -> str:
    from . import autotune, tdp_perfil
    linhas = [f"Desempenho de {titulo}:"]
    a = autotune.load(paths).get(game_id)
    if a:
        fase = {"subindo": "testando um nível acima a cada partida lisa", "fixo": "nível encontrado",
                "manual": "ajuste manual (o automático não mexe)"}.get(a.get("fase"), a.get("fase"))
        linhas.append(f"Qualidade: nível {a.get('level')} — {fase}")
    try:
        w = tdp_perfil.recomendado(paths, game_id, console or "")
        if w:
            linhas.append(f"Consumo máximo que já bastou: {w} W")
    except Exception:  # noqa: BLE001
        pass
    h = historico(paths, game_id)
    if not h:
        linhas.append("Ainda sem partidas medidas.")
        return "\n".join(linhas)
    linhas.append(f"Últimas partidas ({len(h[-5:])} de {len(h)}):")
    for x in h[-5:][::-1]:
        partes = [x.get("at", "")[:10]]
        if x.get("fps_avg"):
            partes.append(f"{x['fps_avg']:.0f} fps (pior 1%: {x.get('fps_low', 0):.0f})")
        if x.get("watts_avg"):
            partes.append(f"{x['watts_avg']} W")
        if x.get("cpu_temp_max"):
            partes.append(f"{x['cpu_temp_max']:.0f}°C")
        partes.append(f"{x.get('minutos', 0)} min")
        if x.get("verdict"):
            partes.append(x["verdict"])
        linhas.append("• " + " · ".join(partes))
    r = regressao(h)
    if r:
        linhas.append("⚠️ " + r)
    return "\n".join(linhas)
